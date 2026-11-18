"""One index definition per rule that check-definition reports, each breaking
only that rule, plus one valid definition as a control.

Each case is (rule, turtle, refusal). `turtle` is a complete definition whose
index is <urn:example:case:{rule}:index>. `refusal` is a fragment of the
error the fork's assembler logs when Fuseki loads it, or None for the
control. Cases with a second index list both in `indexes`.

check_rules_test.py loads every case into one graph and expects exactly the
case's rule for its index. assembler_agreement_test.py starts Fuseki on each
case alone and expects the refusal in its log.
"""

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX sh:   <http://www.w3.org/ns/shacl#>
PREFIX idx:  <urn:jena:lucene:index#>
PREFIX text: <http://jena.apache.org/text#>
PREFIX ex:   <http://example.org/>
"""

# {c} expands to urn:example:case:<rule>, so cases do not share nodes.
VALID_FIELD = '<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField .'
VALID_SHAPE = '<{c}:Book> sh:targetClass ex:Book ; sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] .'
VALID_INDEX = '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes ( <{c}:Book> ) .'


def case(rule, body, refusal, indexes=None):
    c = f"urn:example:case:{rule}"
    return {
        "rule": rule,
        "turtle": PREFIXES + body.replace("{c}", c) + "\n",
        "refusal": refusal,
        "index": f"{c}:index",
        "indexes": [i.replace("{c}", c) for i in (indexes or ["{c}:index"])],
    }


CASES = [
    case("valid", "\n".join([VALID_INDEX, VALID_SHAPE, VALID_FIELD]), None),
    case("directoryMissing",
         "<{c}:index> a text:TextIndexShacl ; text:shapes ( <{c}:Book> ) .\n" + VALID_SHAPE + "\n" + VALID_FIELD,
         "No 'text:directory' property"),
    case("directoryRepeated",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem", "/tmp/second" ; text:shapes ( <{c}:Book> ) .\n'
         + VALID_SHAPE + "\n" + VALID_FIELD,
         "No 'text:directory' property"),
    case("shapesEmpty",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes () .',
         "text:shapes list is empty"),
    case("indexIdRepeated",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:indexId "same" ; text:shapes ( <{c}:Book> ) .\n'
         '<{c}:second> a text:TextIndexShacl ; text:directory "mem" ; text:indexId "same" ; text:shapes ( <{c}:Book> ) .\n'
         + VALID_SHAPE + "\n" + VALID_FIELD,
         "Duplicate text:indexId", indexes=["{c}:index", "{c}:second"]),
    case("shapeNotResource",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes ( <{c}:Book> "Book" ) .\n'
         + VALID_SHAPE + "\n" + VALID_FIELD,
         "text:shapes list item is not a resource"),
    case("targetClassMissing",
         VALID_INDEX + "\n<{c}:Book> sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] .\n" + VALID_FIELD,
         "has no sh:targetClass"),
    case("shapeEmpty",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book .",
         "has no field occurrences"),
    case("legacyShapeField",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ; idx:field <{c}:title> ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] .\n" + VALID_FIELD,
         "uses legacy idx:field"),
    case("docIdFieldDiffers",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes ( <{c}:Book> <{c}:Film> ) .\n'
         + VALID_SHAPE + "\n"
         '<{c}:Film> sh:targetClass ex:Film ; idx:docIdField "filmUri" ;'
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] .\n" + VALID_FIELD,
         "must share the same idx:docIdField"),
    case("occurrenceNotResource",
         VALID_INDEX + '\n<{c}:Book> sh:targetClass ex:Book ; sh:property "title" ,'
         " [ idx:field <{c}:title> ; sh:path rdfs:label ] .\n" + VALID_FIELD,
         "must be a resource"),
    case("occurrenceFieldMissing",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ; sh:property [ sh:path rdfs:label ] .\n" + VALID_FIELD,
         "idx:field"),
    case("pathAndSelf",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ; idx:self true ] .\n" + VALID_FIELD,
         "has both idx:self and sh:path"),
    case("pathMissing",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ; sh:property [ idx:field <{c}:title> ] .\n" + VALID_FIELD,
         "is missing sh:path (or idx:self)"),
    case("selfNotTrue",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] ,"
         " [ idx:field <{c}:title> ; idx:self false ] .\n" + VALID_FIELD,
         "is false"),
    case("selfFieldType",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] ,"
         " [ idx:field <{c}:year> ; idx:self true ] .\n" + VALID_FIELD
         + '\n<{c}:year> idx:fieldName "year" ; idx:fieldType idx:IntField .',
         "binds the focus node with idx:self"),
    case("occurrenceHasFieldData",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ; idx:facetable true ] .\n" + VALID_FIELD,
         "mixes occurrence data with canonical field metadata"),
    case("occurrenceConstraintRejected",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ; sh:minCount 1 ] .\n" + VALID_FIELD,
         "minCount"),
    case("pathUnsupported",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path [ sh:zeroOrMorePath rdfs:label ] ] .\n" + VALID_FIELD,
         "Unsupported SHACL path node"),
    case("fieldNameMissing",
         VALID_INDEX + "\n" + VALID_SHAPE + "\n<{c}:title> idx:fieldType idx:TextField .",
         "is missing idx:fieldName"),
    case("fieldTypeUnknown",
         VALID_INDEX + "\n" + VALID_SHAPE + '\n<{c}:title> idx:fieldName "title" ; idx:fieldType idx:StringField .',
         "Unknown idx:fieldType"),
    case("fieldHasOccurrenceData",
         VALID_INDEX + "\n" + VALID_SHAPE
         + '\n<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField ; sh:path rdfs:label .',
         "must not carry occurrence properties"),
    case("temporalMetadataMissing",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:published> ; sh:path ex:published ] .\n"
         '<{c}:published> idx:fieldName "published" ; idx:fieldType idx:TemporalField .',
         "requires idx:storeLiteralMetadata true"),
    case("normalizerNotKeyword",
         VALID_INDEX + "\n" + VALID_SHAPE
         + '\n<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField ;'
           " idx:normalizer [ a text:LowerCaseKeywordAnalyzer ] .",
         "idx:normalizer is only valid on KEYWORD fields"),
    case("fieldNameShared",
         VALID_INDEX + "\n<{c}:Book> sh:targetClass ex:Book ;"
         " sh:property [ idx:field <{c}:title> ; sh:path rdfs:label ] ,"
         " [ idx:field <{c}:heading> ; sh:path ex:heading ] .\n" + VALID_FIELD
         + '\n<{c}:heading> idx:fieldName "title" ; idx:fieldType idx:TextField .',
         "is claimed by two field IRIs"),
]
