import os
import re
from urllib.parse import urlsplit, unquote

import requests
from qgis import core
from qgis.PyQt import QtCore, QtWidgets
from qgis.utils import iface

from SAP_Operador.modules.qgis.inputs.inputRaster import InputRaster

TIMEOUT = 60
CHUNK = 1024 * 1024
DEFAULT_PORTS = {'http': 80, 'https': 443}


def sameOrigin(url, server):
    """True quando a URL do insumo é do mesmo servidor do SAP (esquema, host
    e porta). Só aí o token do SAP vai no pedido: insumo de outro host não
    recebe a credencial do operador."""
    if not (url and server):
        return False
    a = urlsplit(url)
    b = urlsplit(server if '://' in server else 'http://' + server)
    if not (a.scheme and a.hostname and b.hostname):
        return False
    portA = a.port or DEFAULT_PORTS.get(a.scheme.lower())
    portB = b.port or DEFAULT_PORTS.get((b.scheme or 'http').lower())
    return (
        a.scheme.lower() == (b.scheme or 'http').lower()
        and a.hostname.lower() == b.hostname.lower()
        and portA == portB
    )


def fileNameFor(url, response, fallback):
    """Nome do arquivo: o do Content-Disposition, senão o fim do caminho da
    URL, senão o fallback; sem separador de pasta, para não sair do destino."""
    name = None
    disposition = response.headers.get('Content-Disposition') or ''
    match = re.search(r"filename\*=(?:UTF-8'')?([^;]+)", disposition, re.IGNORECASE)
    if match:
        name = unquote(match.group(1).strip().strip('"'))
    else:
        match = re.search(r'filename="?([^";]+)"?', disposition, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
    if not name:
        name = unquote(os.path.basename(urlsplit(url).path))
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', name or '').strip(' .')
    return name or fallback


class HttpDownload(InputRaster):
    """Insumo tipo 9 (Download via HTTP): baixa o arquivo para a pasta que o
    operador escolhe (como o tipo 1) e o abre como raster ou vetor; o que não
    abre como camada fica na pasta, e o operador recebe o caminho.

    O token do SAP vai no cabeçalho `authorization` só quando a URL é do
    mesmo servidor do SAP (esquema, host e porta)."""

    def __init__(self):
        super(HttpDownload, self).__init__()

    def load(self, fileData):
        url = (fileData.get('caminho') or '').strip()
        name = fileData.get('nome') or 'insumo'
        pathDest = fileData.get('caminho_padrao')
        if urlsplit(url).scheme.lower() not in ('http', 'https'):
            self.showErrorMessageBox(
                '<p>O insumo "{0}" é um download HTTP, mas o caminho não é uma URL http ou https. Nada foi baixado.</p>'.format(name)
            )
            return (False, name)
        if not pathDest:
            self.showErrorMessageBox(
                '<p>O insumo "{0}" não foi baixado: escolha a pasta de destino.</p>'.format(name)
            )
            return (False, name)
        localPath, error = self.download(url, pathDest, name, fileData.get('autenticacao_sap'))
        if error:
            self.showErrorMessageBox('<p>O insumo "{0}" não foi baixado: {1}</p>'.format(name, error))
            return (False, name)
        if self.openLayer(localPath, name, fileData.get('epsg')):
            return (True, localPath)
        self.showInfoMessageBox(
            '<p>O insumo "{0}" foi baixado em "{1}", mas não abre como camada: abra-o pela pasta.</p>'.format(name, localPath)
        )
        return (True, localPath)

    def headersFor(self, url, auth):
        if not auth:
            return {}
        server, token = auth
        if not sameOrigin(url, server):
            return {}
        token = token() if callable(token) else token
        return {'authorization': token} if token else {}

    def download(self, url, pathDest, name, auth=None, session=None):
        """(caminho local, None) ou (None, motivo). O arquivo nasce como
        `.part` e só ganha o nome final completo: um download cancelado ou
        cortado não deixa arquivo pela metade com cara de pronto."""
        headers = self.headersFor(url, auth)
        if session is None:
            session = requests.Session()
            # Como o SapHttp: sem proxy do ambiente para o próprio SAP.
            session.trust_env = not headers
        partPath = None
        try:
            os.makedirs(pathDest, exist_ok=True)
            with session.get(url, headers=headers, stream=True, timeout=TIMEOUT) as response:
                if response.status_code != 200:
                    return None, 'o servidor respondeu HTTP {0}.'.format(response.status_code)
                fileName = fileNameFor(url, response, '{0}.bin'.format(re.sub(r'\W+', '_', name)))
                localPath = os.path.join(pathDest, fileName)
                partPath = localPath + '.part'
                total = int(response.headers.get('Content-Length') or 0)
                progress = self.createProgress(name, total)
                received = 0
                try:
                    with open(partPath, 'wb') as output:
                        for chunk in response.iter_content(CHUNK):
                            if not chunk:
                                continue
                            output.write(chunk)
                            received += len(chunk)
                            if progress is not None:
                                progress.setValue(int(received / total * 100) if total else 0)
                                QtWidgets.QApplication.processEvents()
                                if progress.wasCanceled():
                                    break
                    canceled = progress is not None and progress.wasCanceled()
                finally:
                    if progress is not None:
                        progress.close()
                if canceled:
                    os.remove(partPath)
                    return None, 'download cancelado.'
                if total and received != total:
                    os.remove(partPath)
                    return None, 'download incompleto ({0} de {1} bytes).'.format(received, total)
                os.replace(partPath, localPath)
                return localPath, None
        except (requests.RequestException, OSError) as error:
            if partPath and os.path.exists(partPath):
                try:
                    os.remove(partPath)
                except OSError:
                    pass
            return None, str(error)

    def createProgress(self, name, total):
        if iface is None or QtWidgets.QApplication.instance() is None:
            return None
        progress = QtWidgets.QProgressDialog(
            'Baixando o insumo "{0}"...'.format(name),
            'Cancelar',
            0,
            100 if total else 0,
            iface.mainWindow()
        )
        progress.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setValue(0)
        return progress

    def openLayer(self, localPath, name, epsg=None):
        raster = core.QgsRasterLayer(localPath, name)
        if raster.isValid():
            if epsg and not raster.crs().isValid():
                raster.setCrs(core.QgsCoordinateReferenceSystem.fromEpsgId(int(epsg)))
            self.addMapLayer(raster)
            return True
        vector = core.QgsVectorLayer(localPath, name, 'ogr')
        if vector.isValid():
            self.addMapLayer(vector)
            return True
        return False
