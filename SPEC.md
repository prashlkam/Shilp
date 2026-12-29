# शिल्प भाषा विनिर्देश / Shilp Language Specification

**संस्करण 0.1 · आधार: Python ≥ 3.12**

Shilp की शब्दार्थिकता (semantics) पायथन के **बिलकुल समान** है। हर शिल्प
कार्यक्रम एक पायथन कार्यक्रम है जिसके कीवर्ड, अंतर्निहित नाम और संदेश हिन्दी में
हैं। यह विनिर्देश केवल *वर्तनी* (spelling) परिभाषित करता है — व्याकरण, प्राथमिकता,
मूल्यांकन-क्रम, डेटा मॉडल सब पायथन के भाषा-संदर्भ से ज्यों-के-त्यों लागू होते हैं।

Shilp's semantics are byte-for-byte Python. This document defines only the
surface spelling; for grammar and behavior, the Python Language Reference applies.

## 1. स्रोत फ़ाइलें / Source files

- फ़ाइल विस्तार: **`.shilp`** · संकेतन: **UTF-8** (अनिवार्य)
- पहचानकर्ता (identifiers): पायथन के यूनिकोड नियम — देवनागरी, लातिनी या मिश्रित।
- ऑपरेटर, विराम-चिह्न, हाशिया (indentation): पायथन के समान, प्रतीकात्मक (`+ - * / == :` …)।

## 2. कीवर्ड / Keywords

कठोर कीवर्ड (hard keywords) शिल्प में **आरक्षित** हैं। स्रोत में अंग्रेज़ी पायथन
कीवर्ड (जैसे `if`) लिखना **वाक्यविन्यास त्रुटि** है; अनुवादक सही हिन्दी कीवर्ड
सुझाता है (`क्या आपका मतलब 'अगर' था?`)।

| Python | शिल्प | Python | शिल्प | Python | शिल्प |
|---|---|---|---|---|---|
| `False` | `असत्य` | `elif` | `अन्यथा_अगर` | `not` | `नहीं` |
| `None` | `रिक्त` | `else` | `अन्यथा` | `or` | `या` |
| `True` | `सत्य` | `except` | `पकड़ो` | `pass` | `छोड़ो` |
| `and` | `और` | `finally` | `अंत_में` | `raise` | `उठाओ` |
| `as` | `जैसा` | `for` | `हर` | `return` | `वापस` |
| `assert` | `दावा` | `from` | `से` | `try` | `कोशिश` |
| `async` | `असिंक` | `global` | `वैश्विक` | `while` | `जब_तक` |
| `await` | `प्रतीक्षा` | `if` | `अगर` | `with` | `साथ` |
| `break` | `तोड़ो` | `import` | `आयात` | `yield` | `उपज` |
| `class` | `वर्ग` | `in` | `में` | `lambda` | `लैम्ब्डा` |
| `continue` | `जारी` | `is` | `है` | `nonlocal` | `गैर_स्थानीय` |
| `def` | `कार्य` | `del` | `हटाओ` | | |

मृदु कीवर्ड / soft keywords: `match` → `मिलान`, `case` → `मामला`,
`lazy` → `विलंबित` (पायथन ३.१५+, `विलंबित आयात json`)।
(`type`-कथन और `_` वाइल्डकार्ड v1 में अंग्रेज़ी रूप में ही हैं।)

**शब्द-क्रम पायथन का है**: `x is not None` → `x है नहीं रिक्त`,
`a not in b` → `a नहीं में b`, `raise X from Y` → `उठाओ X से Y`।

## 3. संख्याएँ / Numerals

देवनागरी अंक `०१२३४५६७८९` संख्या-अक्षरशः (numeric literals) में मान्य हैं और
ASCII में रूपांतरित होते हैं: `१२.५e२` ≡ `12.5e2`। ASCII अंक भी मान्य हैं।
पाठ-अक्षरशः के भीतर देवनागरी अंक **अपरिवर्तित** रहते हैं (`"१२३"` एक पाठ है);
f-string के `{...}` क्षेत्र कोड हैं, वहाँ रूपांतरण होता है।

## 4. अंतर्निहित नाम / Builtins

हिन्दी नाम वास्तविक पायथन builtins के **उपनाम** (same objects) हैं; अंग्रेज़ी नाम
भी उपलब्ध रहते हैं। पूरी तालिका: [shilp/shabdkosh/hi.toml](shilp/shabdkosh/hi.toml)। चुनी हुई प्रविष्टियाँ:

| शिल्प | Python | शिल्प | Python | शिल्प | Python |
|---|---|---|---|---|---|
| `छापो` | `print` | `पूर्णांक` | `int` | `लंबाई` | `len` |
| `पूछो` | `input` | `दशमलव` | `float` | `श्रेणी` | `range` |
| `खोलो` | `open` | `पाठ` | `str` | `योग` | `sum` |
| `सहायता` | `help` | `सूची` | `list` | `न्यूनतम`/`अधिकतम` | `min`/`max` |
| `प्रकार` | `type` | `शब्दकोश` | `dict` | `क्रमबद्ध` | `sorted` |
| `उदाहरण_है` | `isinstance` | `समुच्चय` | `set` | `क्रमांकित` | `enumerate` |

त्रुटि-वर्गों के उपनाम भी हैं: `त्रुटि` (Exception), `मान_त्रुटि` (ValueError),
`प्रकार_त्रुटि` (TypeError), `कुंजी_त्रुटि` (KeyError), `शून्य_भाग_त्रुटि`
(ZeroDivisionError) आदि — `उठाओ`/`पकड़ो` के साथ प्रयोग करें।
अतिरिक्त: `बाहर()` = कार्यक्रम से निकास।

## 5. v1 की सीमा-रेखा / v1 scope line

- **विधियाँ/गुण अंग्रेज़ी में रहते हैं**: `.append`, `.split`, `.keys`, `__init__` आदि।
  (इन्हें बदलना पायथन की object-identity शब्दार्थिकता तोड़ देता — भविष्य में
  प्रलेखन/संपादक-पूर्ति से हल होगा।)
- **मानक पुस्तकालय और pip पैकेज** अंग्रेज़ी नामों से आयात होते हैं: `आयात math`।
- `type`-कथन (PEP 695) और डिकोडर जैसी दुर्लभ सुविधाएँ अंग्रेज़ी पहचानकर्ताओं के साथ काम करती हैं।

## 6. निर्गम / Runtime output

- अनुरेखण-शीर्षक: `अनुरेखण (सबसे हालिया कॉल अंतिम):`
- फ़्रेम: `  फ़ाइल "<नाम>", पंक्ति <न>, कार्य '<क>' में` (शीर्ष स्तर = `<मुख्य स्तर>`)
- अंतिम पंक्ति: `<हिन्दी नाम> (<EnglishName>): <हिन्दी संदेश>` — अंग्रेज़ी वर्ग-नाम
  खोज-योग्यता के लिए सदा साथ रहता है।
- अनूदित न हो सके संदेश मूल अंग्रेज़ी रूप में दिखते हैं (अनुवादक कभी विफल नहीं होता)।
- चेतावनियाँ: `<फ़ाइल>:<पंक्ति>: <हिन्दी वर्ग>: <संदेश>`
- `SHILP_ANKA=deva` सेट करने पर पंक्ति-संख्याएँ देवनागरी अंकों में दिखती हैं (`native`: चुनी हुई भाषा के अंक)।

## 7. मॉड्यूल / Modules

`आयात नाम` पहले सामान्य पायथन आयात आज़माता है; `.shilp` फ़ाइलें एक meta-path
finder से मिलती हैं (`नाम.shilp` या `नाम/__init__.shilp`, `sys.path` पर)।
मुख्य फ़ाइल `__name__ == "__main__"` के साथ चलती है।

## 8. आरक्षण / Reservations

- हिन्दी कीवर्ड (धारा 2) पहचानकर्ता नहीं हो सकते।
- कीवर्ड की पहचान दिखने वाले रूप से होती है: `ड़` एक अक्षर हो या `ड` + नुक़्ता, `तोड़ो` वही कीवर्ड है।
  Keywords match however their letters are encoded.
- `anuvad --ulta` उस पायथन कोड को नहीं बदलता जिसमें कोई नाम शिल्प कीवर्ड हो (जैसे `हर = 1`); पहले नाम बदलें।
  Reverse translation reports such names instead of producing a broken program.
- अंग्रेज़ी कठोर कीवर्ड स्रोत में कहीं भी (NAME के रूप में) मान्य नहीं।
- मृदु कीवर्ड (`मिलान`, `मामला`, `विलंबित`) पायथन की तरह प्रासंगिक हैं — पहचानकर्ता के रूप में प्रयोग वैध है।

## 9. भाषाएँ / Languages

यह विनिर्देश हिन्दी शब्दों में लिखा है; अन्य भाषाओं में केवल शब्द बदलते हैं, नियम नहीं।
This document uses the Hindi words. Other languages change only the words, not the rules.

- **स्रोत भाषा / source language**, first match wins: a `# shilp: ta` comment in the first two lines,
  `language = "ta"` in the nearest `shilp.toml`, `--lang`, `SHILP_LANG`, the user's default, Hindi.
- **प्रदर्शन भाषा / display language** (errors, help, prompts): `--lang`, `SHILP_LANG`, the user's default, Hindi.
  Keywords quoted in an error are shown in the file's own language.
- Each module sees only its own language's builtins, plus the English names.
- Digits of any Indian script are accepted in numbers, whichever language the file uses.
- For right-to-left source lines, a syntax error quotes the exact spot (`^^^ )`) instead of marking a column.
