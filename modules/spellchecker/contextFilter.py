"""Filtros de contexto que reduzem falsos positivos do corretor do atributo `nome`.

Módulo em Python puro (sem Qt/QGIS), portanto testável isoladamente.

Regras, em ordem:
  1. Tokenização Unicode; URLs, e-mails e caminhos viram quebra de palavra.
  2. Tokens de uma letra, só números ou com número são ignorados.
  3. Sigla (token todo em maiúsculas) é ignorada, exceto quando o texto inteiro
     está em maiúsculas (aí cada palavra é verificada normalmente).
  4. Palavra capitalizada e desconhecida não é marcada quando vem logo após um
     genérico toponímico (Rio, Serra, Fazenda...) ou, fora de texto em
     maiúsculas, após outra palavra capitalizada.
  5. Palavra capitalizada que o vocabulário da camada já conhece (recorrente em
     N feições) não é marcada.
"""
import logging
import re
from collections import Counter
from dataclasses import dataclass, field

logger = logging.getLogger('SAP_Operador.spellchecker')

DEFAULT_GENERICS = frozenset({
    # acidentes geográficos e feições
    'rio', 'corrego', 'córrego', 'ribeirao', 'ribeirão', 'riacho', 'igarape', 'igarapé',
    'serra', 'morro', 'monte', 'pico', 'chapada', 'planalto', 'vale', 'cabo', 'ponta',
    'ilha', 'lago', 'lagoa', 'baia', 'baía', 'praia', 'enseada', 'canal', 'cachoeira',
    'barragem', 'represa', 'acude', 'açude', 'ponte', 'usina',
    # assentamentos e vias
    'fazenda', 'sitio', 'sítio', 'vila', 'bairro', 'povoado', 'distrito', 'municipio',
    'município', 'cidade', 'colonia', 'colônia', 'parque', 'reserva', 'estrada',
    'rodovia', 'avenida', 'rua', 'travessa', 'praca', 'praça', 'largo', 'alameda',
    # tratamentos e hagiônimos
    'santa', 'santo', 'sao', 'são', 'nossa', 'senhora', 'dom', 'dona', 'doutor', 'dr',
    'dra', 'professor', 'prof', 'presidente', 'general', 'coronel', 'marechal',
    'almirante', 'governador', 'major', 'capitao', 'capitão',
})

CONNECTORS = frozenset({'de', 'da', 'do', 'das', 'dos', 'd'})

# palavra = letras e números (inclusive acentuados), com partes ligadas por hífen
TOKEN_PATTERN = re.compile(r"[^\W_]+(?:-[^\W_]+)*")
SKIP_PATTERN = re.compile(
    r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|[A-Za-z]:\\\S+|(?:/[\w.\-~%]+){2,}/?",
    re.IGNORECASE,
)
SENTENCE_END = '.!?:;…\n'
OPENERS = ' \t"\'“‘(¿¡[-–—•*'


@dataclass
class ContextOptions:
    """Opções do filtro (todas ligadas por padrão)."""

    ignoreUppercase: bool = True
    ignoreNumbers: bool = True
    ignoreUrls: bool = True
    properNounContext: bool = True
    properNounChain: bool = True
    vocabularyMinCount: int = 10
    vocabularyMaxFeatures: int = 100000
    generics: frozenset = field(default_factory=lambda: DEFAULT_GENERICS)


def tokenize(text, options=None):
    """Retorna [(palavra, início, fim)]; URLs, e-mails e caminhos viram quebra."""
    if not text:
        return []
    options = options or ContextOptions()
    if options.ignoreUrls:
        text = SKIP_PATTERN.sub(lambda match: '\0' * len(match.group()), text)
    return [(match.group(), match.start(), match.end()) for match in TOKEN_PATTERN.finditer(text)]


def isUppercaseText(tokens):
    """True se o texto tem 2 ou mais palavras e todas estão em maiúsculas."""
    words = [word for word, _, _ in tokens if not any(char.isdigit() for char in word)]
    return len(words) >= 2 and all(word.isupper() for word in words)


def isJoined(text, previous, currentStart):
    """True se só há espaço, hífen ou apóstrofo entre os tokens (ou ponto após inicial)."""
    gap = text[previous[2]:currentStart]
    if gap.strip(" \t-–'’") == '':
        return True
    word = previous[0]
    return len(word) == 1 and word.isupper() and gap.strip(' \t.') == ''


def hasProperNounContext(text, tokens, index, options, allowChain):
    """True se o token `index` vem após genérico toponímico ou (opcional) após capitalizada."""
    current = index
    previousIndex = index - 1
    while previousIndex >= 0:
        if not isJoined(text, tokens[previousIndex], tokens[current][1]):
            return False
        previous = tokens[previousIndex][0]
        if previous in CONNECTORS:  # "Serra do Borscenheiger": pula o conectivo
            current = previousIndex
            previousIndex -= 1
            continue
        if previous.casefold() in options.generics:
            return True
        return allowChain and previous[0].isupper()
    return False


def getSkipReason(text, tokens, index, isCorrect, options, ignored, properKnown, uppercaseText):
    """Motivo para não marcar o token, ou None se ele deve ser marcado."""
    word = tokens[index][0]
    if len(word) < 2:
        return 'curta'
    if word.isdigit():
        return 'número'
    if options.ignoreNumbers and any(char.isdigit() for char in word):
        return 'contém número'
    key = word.casefold()
    if key in ignored:
        return 'ignorada'
    if options.ignoreUppercase and word.isupper() and not uppercaseText:
        return 'sigla'
    if isCorrect(word):
        return 'no dicionário'
    if word[0].isupper():
        if key in properKnown:
            return 'vocabulário da camada'
        allowChain = options.properNounChain and not uppercaseText
        if options.properNounContext and hasProperNounContext(text, tokens, index, options, allowChain):
            return 'contexto de nome próprio'
    return None


def findMisspelled(text, isCorrect, options=None, ignored=frozenset(), properKnown=frozenset()):
    """Retorna [(início, fim, palavra)] das palavras que devem ser marcadas.

    isCorrect  : função palavra -> True se a ortografia está correta
    ignored    : palavras (casefold) ignoradas em qualquer caixa
    properKnown: palavras (casefold) conhecidas apenas quando capitalizadas
    """
    options = options or ContextOptions()
    tokens = tokenize(text, options)
    uppercaseText = isUppercaseText(tokens)
    result = []
    for index, (word, start, end) in enumerate(tokens):
        reason = getSkipReason(text, tokens, index, isCorrect, options, ignored, properKnown, uppercaseText)
        if reason is None:
            result.append((start, end, text[start:end]))
            logger.debug('marcada: %r', word)
        else:
            logger.debug('aceita: %r (%s)', word, reason)
    return result


def collectCapitalizedUnknown(text, isCorrect, options):
    """Palavras capitalizadas e desconhecidas de um texto (casefold), uma vez cada."""
    tokens = tokenize(text, options)
    uppercaseText = isUppercaseText(tokens)
    found = set()
    for word, _, _ in tokens:
        if len(word) < 2 or not word[0].isupper() or word.isdigit() or any(char.isdigit() for char in word):
            continue
        if options.ignoreUppercase and word.isupper() and not uppercaseText:
            continue
        if not isCorrect(word):
            found.add(word.casefold())
    return found


def buildVocabulary(texts, isCorrect, options):
    """Palavras capitalizadas e desconhecidas presentes em N ou mais textos (feições)."""
    if options.vocabularyMinCount <= 0:
        return set()
    counter = Counter()
    for number, text in enumerate(texts):
        if number >= options.vocabularyMaxFeatures:
            logger.info('Vocabulário limitado às primeiras %d feições', options.vocabularyMaxFeatures)
            break
        if text:
            counter.update(collectCapitalizedUnknown(text, isCorrect, options))
    vocabulary = {word for word, count in counter.items() if count >= options.vocabularyMinCount}
    logger.debug('vocabulário: %d palavras', len(vocabulary))
    return vocabulary
