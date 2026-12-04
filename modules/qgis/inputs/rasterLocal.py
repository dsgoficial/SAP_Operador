from qgis.PyQt import QtCore, uic, QtWidgets
import os, platform
from qgis import core, gui, utils
from SAP_Operador.modules.qgis.inputs.inputRaster import InputRaster
from SAP_Operador.modules.qgis.widgets.authSMB import AuthSMB
import copy
import subprocess

class RasterLocal(InputRaster):

    def __init__(self):
        super(RasterLocal, self).__init__()
    
    def load(self, fileData):
        fileDataOutput = self.download(fileData)
        if not fileDataOutput:
            return (False, '<p>"{0}": falha no download do arquivo</p>'.format( fileData['caminho'] ) )
        if not self.loadRaster( fileDataOutput['caminho_arquivo'], fileDataOutput['nome'], fileDataOutput['epsg'] ):
            return (False, '<p>"{0}": falha ao carregar arquivo tente carregar manualmente</p>'.format( fileDataOutput['caminho_arquivo'] ) )
        return (True, '<p>"{0}": arquivo carregado com sucesso</p>'.format( fileDataOutput['caminho_arquivo'] ))

    def getAuthSMB(self):
        authSMB = AuthSMB(utils.iface.mainWindow())
        r = authSMB.exec()
        if not r:
            return
        return authSMB

    def getPythonVersion(self):
        try:
            import smbc
            return "python3"
        except:
            return "python"

    def getScriptPath(self):
        script_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'scripts',
            'getFileBySMB.py'
        )
        return script_path

    def download(self, fileData):
        fileDataOutput = copy.deepcopy(fileData)
        try:
            downloadFunction = self.getDownloadFunction()
            localFilePath = downloadFunction( fileDataOutput['caminho'], fileDataOutput['caminho_padrao'] )  
            if not( localFilePath and os.path.exists( localFilePath ) ):
                return
            fileDataOutput['caminho_arquivo'] = localFilePath
            return fileDataOutput
        except Exception as e:
            return

    def createDestinationPath(self, pathDest):
        try:
            os.makedirs(pathDest)
        except FileExistsError:
            pass

    def getDownloadFunction(self):
        if platform.system() == 'Windows':
            return self.downloadFileWindows
        return self.downloadFileLinux

    def downloadFileWindows(self, pathOrigin, pathDest):
        pathOrigin = pathOrigin.replace(u"/", u"\\")
        fileName = pathOrigin.split(u"\\")[-1]
        pathDest = pathDest.replace(u"/", u"\\")
        localFilePath = os.path.join(pathDest, fileName)
        command = u'copy "{0}" "{1}"'.format(pathOrigin, pathDest)
        self.createDestinationPath(pathDest)
        self.runSystemCommand(command)
        return localFilePath
    
    def runSystemCommand(self, command):
        proc = os.popen(command)  
        result = proc.read()
        proc.close()

    def downloadFileLinux(self, pathOrigin, pathDest):
        authSMB = self.getAuthSMB()
        if not authSMB:
            return
        pathOrigin = pathOrigin.replace(u"\\", u"/")
        fileName = pathOrigin.split(u"/")[-1] 
        localFilePath = os.path.join(pathDest, fileName)
        self.createDestinationPath(pathDest)
        # A senha não vai mais na linha de comando, que qualquer usuário da
        # máquina lê (ps, /proc/<pid>/cmdline): usuário, senha e domínio vão
        # no ambiente só do processo filho (/proc/<pid>/environ é do dono), e
        # a lista de argumentos dispensa o shell (caminho com espaço ou aspas
        # não quebra o comando).
        subprocess.run(
            self.buildSmbCommand(pathOrigin, localFilePath),
            env=self.buildSmbEnv(authSMB),
            check=False
        )
        return localFilePath

    def buildSmbCommand(self, pathOrigin, localFilePath):
        return [
            self.getPythonVersion(),
            self.getScriptPath(),
            "smb:{0}".format(pathOrigin),
            localFilePath
        ]

    @staticmethod
    def buildSmbEnv(authSMB):
        env = dict(os.environ)
        env['SAP_SMB_USER'] = authSMB.user or ''
        env['SAP_SMB_PASSWORD'] = authSMB.passwd or ''
        env['SAP_SMB_DOMAIN'] = authSMB.domain or ''
        return env
        