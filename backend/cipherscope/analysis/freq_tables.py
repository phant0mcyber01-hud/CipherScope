"""Reference letter frequencies, common bigrams, and words for EN and RU."""

from __future__ import annotations

EN_FREQ: dict[str, float] = {
    "A": 8.167, "B": 1.492, "C": 2.782, "D": 4.253, "E": 12.702, "F": 2.228,
    "G": 2.015, "H": 6.094, "I": 6.966, "J": 0.153, "K": 0.772, "L": 4.025,
    "M": 2.406, "N": 6.749, "O": 7.507, "P": 1.929, "Q": 0.095, "R": 5.987,
    "S": 6.327, "T": 9.056, "U": 2.758, "V": 0.978, "W": 2.360, "X": 0.150,
    "Y": 1.974, "Z": 0.074,
}

RU_FREQ: dict[str, float] = {
    "О": 10.97, "Е": 8.45, "А": 8.01, "И": 7.35, "Н": 6.70, "Т": 6.26,
    "С": 5.47, "Р": 4.73, "В": 4.54, "Л": 4.40, "К": 3.49, "М": 3.21,
    "Д": 2.98, "П": 2.81, "У": 2.62, "Я": 2.01, "Ы": 1.90, "Ь": 1.74,
    "Г": 1.70, "З": 1.65, "Б": 1.59, "Ч": 1.44, "Й": 1.21, "Х": 0.97,
    "Ж": 0.94, "Ш": 0.73, "Ю": 0.64, "Ц": 0.48, "Щ": 0.36, "Э": 0.32,
    "Ф": 0.26, "Ъ": 0.04, "Ё": 0.04,
}

EN_COMMON_BIGRAMS = {
    "TH", "HE", "IN", "ER", "AN", "RE", "ON", "AT", "EN", "ND", "TI", "ES",
    "OR", "TE", "OF", "ED", "IS", "IT", "AL", "AR", "ST", "TO", "NT", "NG",
    "SE", "HA", "AS", "OU", "IO", "LE", "VE", "CO", "ME", "DE", "HI", "RI",
}

RU_COMMON_BIGRAMS = {
    "СТ", "НО", "ЕН", "ТО", "НА", "ОВ", "НИ", "РА", "ВО", "КО", "РО", "НЕ",
    "ПО", "ЕР", "ОР", "ОС", "ПР", "ЛИ", "ЛА", "ОЛ", "ОТ", "АТ", "ТА", "РЕ",
    "ЕЛ", "ТЬ", "ГО", "ТЕ", "КА", "ИН", "ЕТ", "ОГ", "ОД", "ЛЕ", "ВА", "ЕС",
}

EN_COMMON_WORDS = {
    "THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU", "ALL", "CAN", "HER", "WAS",
    "ONE", "OUR", "OUT", "DAY", "GET", "HAS", "HIM", "HIS", "HOW", "ITS", "MAY",
    "NEW", "NOW", "OLD", "SEE", "TWO", "WHO", "WAY", "THAT", "WITH", "HAVE",
    "THIS", "WILL", "YOUR", "FROM", "THEY", "KNOW", "WANT", "BEEN", "GOOD",
    "MUCH", "SOME", "TIME", "VERY", "WHEN", "COME", "HERE", "JUST", "LIKE",
    "LONG", "MAKE", "MANY", "MORE", "ONLY", "OVER", "SUCH", "TAKE", "THAN",
    "THEM", "WELL", "WERE", "HELLO", "WORLD", "SECRET", "CIPHER", "KEY",
    "MESSAGE", "WELCOME", "PILGRIM", "WISDOM", "TRUTH", "DIVINITY", "PRIME",
    "FIND", "PATH", "LIBER", "PRIMUS", "CICADA", "ATTACK", "DAWN", "TEST",
    "FLAG", "DECODE", "HIDDEN", "TEXT", "CODE", "ENCRYPT", "DECRYPT", "MEET",
    "MUST", "SEEK", "SHALL", "INTO", "EACH", "BOOK", "BELIEVE", "NOTHING",
    "EVERYTHING", "IS", "IN", "TO", "OF", "IT", "BE", "AS", "AT", "SO", "WE",
    "HE", "BY", "OR", "ON", "DO", "IF", "ME", "MY", "UP", "AN", "GO", "NO",
}

RU_COMMON_WORDS = {
    "И", "В", "НЕ", "НА", "Я", "ЧТО", "ТО", "С", "ОН", "А", "ПО", "К", "НО",
    "ОНИ", "МЫ", "ИЗ", "У", "ЗА", "О", "ЖЕ", "БЫ", "ТАК", "ОТ", "ВСЕ", "ВСЁ",
    "ДЛЯ", "КАК", "ЭТО", "ПРИ", "ЕГО", "ИЛИ", "НЕТ", "УЖЕ", "ДО", "ОНА", "МНЕ",
    "ВАС", "ВАМ", "НАС", "ТУТ", "ТАМ", "ГДЕ", "КТО", "ПРИВЕТ", "МИР", "ТЕКСТ",
    "ШИФР", "КЛЮЧ", "ТАЙНА", "СЕКРЕТ", "СООБЩЕНИЕ", "ПРОВЕРКА", "КОД", "ОТВЕТ",
    "ДОБРО", "ПОЖАЛОВАТЬ", "ПИЛИГРИМ", "ИСТИНА", "МУДРОСТЬ", "СИСТЕМА",
}


def get_expected_table(lang: str) -> dict[str, float]:
    return RU_FREQ if lang.upper() == "RU" else EN_FREQ
