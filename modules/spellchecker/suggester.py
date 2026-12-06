import logging

logger = logging.getLogger('SAP_Operador.spellchecker')


def _walk(root, word, maxDistance):
    """Percorre a trie (ternária) calculando a distância de Damerau-Levenshtein
    (transposição adjacente conta 1) linha a linha, podando ramos cuja
    distância mínima já excede maxDistance. Percurso iterativo, pois a árvore
    pode ter cadeias lo/hi profundas (dicionário inserido em ordem alfabética).

    Retorna {palavra: distância}.
    """
    size = len(word)
    firstRow = list(range(size + 1))
    found = {}
    # (nó, prefixo até o pai do nó, linha do pai, linha do avô)
    stack = [(root, '', firstRow, None)]
    while stack:
        node, prefix, parentRow, grandRow = stack.pop()
        if node is None:
            continue
        # irmãos lo/hi partilham o mesmo prefixo e as mesmas linhas
        stack.append((node.lo, prefix, parentRow, grandRow))
        stack.append((node.hi, prefix, parentRow, grandRow))
        char = node.char
        row = [parentRow[0] + 1]
        for col in range(1, size + 1):
            cost = 0 if word[col - 1] == char else 1
            value = min(
                row[col - 1] + 1,
                parentRow[col] + 1,
                parentRow[col - 1] + cost
            )
            if (
                grandRow is not None
                and col > 1
                and char == word[col - 2]
                and prefix
                and prefix[-1] == word[col - 1]
            ):
                value = min(value, grandRow[col - 2] + 1)
            row.append(value)
        current = prefix + char
        if node.endpoint and row[size] <= maxDistance:
            found[current] = row[size]
        if min(row) <= maxDistance:
            stack.append((node.eq, current, row, parentRow))
    return found


def _commonPrefix(first, second):
    size = 0
    for charA, charB in zip(first, second):
        if charA != charB:
            break
        size += 1
    return size


def suggest(trie, word, maxDistance=2, limit=8):
    """Sugere palavras do dicionário parecidas com `word`.

    Tenta distância 1 e só amplia até maxDistance se houver menos de `limit`
    candidatas, o que mantém a busca rápida. Ordena por distância, depois por
    prefixo em comum, diferença de tamanho e ordem alfabética.
    """
    word = (word or '').lower()
    if not word or trie is None or trie.root is None:
        return []
    candidates = {}
    for distance in range(1, maxDistance + 1):
        candidates = _walk(trie.root, word, distance)
        candidates.pop(word, None)
        if len(candidates) >= limit:
            break
    ranked = sorted(
        candidates.items(),
        key=lambda item: (
            item[1],
            -_commonPrefix(item[0], word),
            abs(len(item[0]) - len(word)),
            item[0]
        )
    )
    return [candidate for candidate, _ in ranked[:limit]]
