"""Aviso de caminho longo (decisão do chefe da DGEO, 2026-12-05).

O `qgis-bin.exe` do Windows não abre arquivo com caminho acima de 260
caracteres (o `python.exe` abre), e o DsgTools tem módulos fundos: com a pasta
do perfil ou de plugins do QGIS acima de 200 caracteres, o DsgTools quebra ao
carregar (`ModuleNotFoundError` de um módulo que existe no disco), e com ele as
rotinas, a revisão e o menu de aquisição do SAP Operador. O aviso sai ao abrir
o QGIS, com a orientação, antes de o operador achar que o plugin está com
defeito.
"""
import os
import sys

from qgis import core

LIMIT = 200
LOG_TAG = 'SAP Operador'


def qgisPaths():
    """(pasta do perfil ativo, [pastas de plugins]) deste QGIS: a do perfil e a
    pasta onde este plugin está instalado, quando for outra."""
    profile = core.QgsApplication.qgisSettingsDirPath()
    plugins = [os.path.join(profile, 'python', 'plugins')]
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    plugins.append(here)
    return profile, plugins


def longPaths(profile, plugins, limit=LIMIT):
    """[(rótulo, caminho, tamanho)] das pastas com mais de `limit` caracteres."""
    found = []
    seen = set()
    candidates = [('pasta do perfil do QGIS', profile)] + [('pasta de plugins do QGIS', p) for p in plugins or []]
    for label, path in candidates:
        if not path:
            continue
        path = os.path.normpath(os.path.abspath(str(path)))
        key = os.path.normcase(path)
        if key in seen:
            continue
        seen.add(key)
        if len(path) > limit:
            found.append((label, path, len(path)))
    return found


def warningText(found, limit=LIMIT):
    """O aviso ao operador, com a orientação."""
    lines = ''.join(
        '<li>{0}: {1} caracteres<br><code>{2}</code></li>'.format(label, size, path)
        for label, path, size in found
    )
    return (
        '<p><b>Caminho longo demais para o QGIS no Windows.</b></p>'
        '<ul>{0}</ul>'
        '<p>Com a pasta do perfil ou de plugins acima de {1} caracteres, o DsgTools '
        'falha ao carregar (o QGIS não abre arquivo com caminho acima de 260 caracteres), '
        'e com ele as rotinas, a revisão e o menu de aquisição do SAP Operador.</p>'
        '<p><b>O que fazer:</b> feche o QGIS, copie a pasta do perfil para uma pasta curta '
        '(por exemplo <code>C:\\QGIS\\profiles\\default</code>) e abra o QGIS por um atalho com '
        '<code>--profiles-path C:\\QGIS</code>. Se não puder fazer isso, chame o suporte da seção.</p>'
    ).format(lines, limit)


def warnLongPaths(iface=None, platform=None, paths=None):
    """Confere as pastas e avisa na barra de mensagens do QGIS e no log, só no
    Windows. Devolve o que achou ([] sem aviso)."""
    if (platform or sys.platform) != 'win32':
        return []
    profile, plugins = paths if paths is not None else qgisPaths()
    found = longPaths(profile, plugins)
    if not found:
        return []
    text = warningText(found)
    core.QgsMessageLog.logMessage(text, LOG_TAG, core.Qgis.MessageLevel.Warning)
    if iface is not None:
        try:
            iface.messageBar().pushMessage(
                'SAP Operador',
                'Caminho do perfil ou de plugins do QGIS com mais de {0} caracteres: o DsgTools pode não carregar. '
                'Veja a orientação no painel de mensagens, aba "SAP Operador".'.format(LIMIT),
                level=core.Qgis.MessageLevel.Warning,
                duration=0
            )
        except (AttributeError, RuntimeError):
            pass
    return found
