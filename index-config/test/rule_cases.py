"""A failing and a passing index definition for each check in queries/checks/.

Each case is a dict with:
- rule: the ?rule value its check query returns
- fail: a complete definition that breaks only that rule
- pass: the same definition corrected, which breaks no rule
- refusal: a fragment of the error the fork's assembler logs when Fuseki
  loads `fail`
- indexes: the index IRIs a Fuseki dataset must name for the case

In `fail` and `pass`, {c} stands for urn:example:case:<rule>:fail or
urn:example:case:<rule>:pass, so no two definitions share a node.

check_rules_test.py runs every check over all definitions together.
assembler_agreement_test.py starts Fuseki on each definition alone.
"""

PREFIXES = """PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>
PREFIX sh:   <http://www.w3.org/ns/shacl#>
PREFIX idx:  <urn:jena:lucene:index#>
PREFIX text: <http://jena.apache.org/text#>
PREFIX ex:   <http://example.org/>
"""

TITLE = '<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField .'
TITLE_OCCURRENCE = "[ idx:field <{c}:title> ; sh:path rdfs:label ]"


def index(extra="", shapes="<{c}:Book>"):
    return f'<{{c}}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes ( {shapes} ) {extra}.'


def book(members=TITLE_OCCURRENCE, extra=""):
    return f"<{{c}}:Book> sh:targetClass ex:Book ; sh:property {members} {extra}."


VALID = "\n".join([index(), book(), TITLE])

# A shape whose identifiers are child records: (ex:propertyID, ex:value) pairs.
ID_FIELDS = ('<{c}:idType> idx:fieldName "idType" ; idx:fieldType idx:KeywordField ; idx:facetable true .\n'
             '<{c}:idValue> idx:fieldName "idValue" ; idx:fieldType idx:KeywordField ; idx:facetable true .')
ID_PROPERTIES = ("idx:property [ idx:field <{c}:idType> ; sh:path ex:propertyID ] ,"
                 " [ idx:field <{c}:idValue> ; sh:path ex:value ]")


def nested_block(block):
    return "\n".join([index(), book(extra=f"; idx:nested [ {block} ] "), TITLE, ID_FIELDS])


JOIN_BLOCK = "idx:joinPath ex:identifier ; " + ID_PROPERTIES

# A shape whose measurements come from test/sample-measurements.csv.
MEASURE_FIELD = '<{c}:value> idx:fieldName "value" ; idx:fieldType idx:DoubleField .'
SOURCE_PARTS = {
    "format": "idx:format idx:CsvFile",
    "location": 'idx:location "/data/measurements.csv"',
    "subject": 'idx:subjectColumn "iri"',
    "column": 'idx:column [ idx:columnName "value" ; idx:field <{c}:value> ]',
}


def external(block_extra="", drop=(), replace=None, fields=MEASURE_FIELD, name=True):
    parts = dict(SOURCE_PARTS)
    parts.update(replace or {})
    for key in drop:
        parts.pop(key)
    source = " ; ".join(parts.values())
    block = ('idx:nestedName "measurement" ; ' if name else "") + f"idx:externalSource [ {source} ] {block_extra}"
    return "\n".join([index(), book(extra=f"; idx:nested [ {block} ] "), TITLE, fields])


# A shape with a two-level facet hierarchy, country then state.
PLACE_FIELDS = ('<{c}:country> idx:fieldName "country" ; idx:fieldType idx:KeywordField ; idx:facetable true .\n'
                '<{c}:state> idx:fieldName "state" ; idx:fieldType idx:KeywordField ; idx:facetable true .')
PLACE_OCCURRENCES = (TITLE_OCCURRENCE + " , [ idx:field <{c}:country> ; sh:path ex:country ] ,"
                     " [ idx:field <{c}:state> ; sh:path ex:state ]")


def hierarchy(value):
    return "\n".join([index(), book(PLACE_OCCURRENCES, f"; idx:facetHierarchy {value} "), TITLE, PLACE_FIELDS])


# A shape reading its collar identifier through a sh:node step.
COLLAR_FIELD = '<{c}:collarId> idx:fieldName "collarId" ; idx:fieldType idx:KeywordField .'
COLLAR_SHAPE = ("<{c}:CollarShape> sh:property [ sh:path ex:propertyID ; sh:hasValue ex:CollarId ] ,"
                " [ sh:path ex:value ; idx:field <{c}:collarId> ] .")


def step(step_extra="", node_shape=COLLAR_SHAPE, more=""):
    member = f"[ sh:path ex:identifier ; sh:node <{{c}}:CollarShape> {step_extra}]"
    return "\n".join([index(), book(TITLE_OCCURRENCE + " , " + member), TITLE, COLLAR_FIELD, node_shape, more])


def field(definition, occurrence="[ idx:field <{c}:title> ; sh:path rdfs:label ]"):
    return "\n".join([index(), book(occurrence), definition])


def case(rule, fail, passing, refusal, indexes=("{c}:index",)):
    return {"rule": rule, "fail": fail, "pass": passing, "refusal": refusal, "indexes": list(indexes)}


CASES = [
    # ---- index ----
    case("directoryMissing",
         "\n".join(["<{c}:index> a text:TextIndexShacl ; text:shapes ( <{c}:Book> ) .", book(), TITLE]),
         VALID, "No 'text:directory' property"),
    case("directoryRepeated",
         "\n".join([index('; text:directory "/tmp/second" '), book(), TITLE]),
         VALID, "No 'text:directory' property"),
    case("shapesEmpty",
         '<{c}:index> a text:TextIndexShacl ; text:directory "mem" ; text:shapes () .',
         VALID, "text:shapes list is empty"),
    case("indexIdRepeated",
         "\n".join([index('; text:indexId "same" '),
                    '<{c}:second> a text:TextIndexShacl ; text:directory "mem" ; text:indexId "same" ;'
                    " text:shapes ( <{c}:Book> ) .", book(), TITLE]),
         "\n".join([index('; text:indexId "one" '),
                    '<{c}:second> a text:TextIndexShacl ; text:directory "mem" ; text:indexId "two" ;'
                    " text:shapes ( <{c}:Book> ) .", book(), TITLE]),
         "Duplicate text:indexId", indexes=("{c}:index", "{c}:second")),
    case("indexAnalyzerNotResource",
         "\n".join([index('; text:analyzer "standard" '), book(), TITLE]),
         "\n".join([index("; text:analyzer [ a text:StandardAnalyzer ] "), book(), TITLE]),
         "Text analyzer property is not a resource"),
    case("indexAnalyzerTypeUnknown",
         "\n".join([index("; text:analyzer [ text:tokenized true ] "), book(), TITLE]),
         "\n".join([index("; text:analyzer [ a text:SimpleAnalyzer ] "), book(), TITLE]),
         "has no most specific type"),
    case("indexSettingNotBoolean",
         "\n".join([index('; text:exposeConfig "yes" '), book(), TITLE]),
         "\n".join([index("; text:exposeConfig true "), book(), TITLE]),
         "text:exposeConfig property must be a boolean"),
    case("maxFacetHitsNotInteger",
         "\n".join([index('; text:maxFacetHits "lots" '), book(), TITLE]),
         "\n".join([index("; text:maxFacetHits 1000 "), book(), TITLE]),
         "For input string: \"lots\""),
    case("phraseQueriesNeedWhitespaceSplit",
         "\n".join([index("; text:splitOnWhitespace false "), book(), TITLE]),
         "\n".join([index("; text:splitOnWhitespace false ; text:autoGeneratePhraseQueries false "), book(), TITLE]),
         "text:autoGeneratePhraseQueries true needs text:splitOnWhitespace true"),

    # ---- shape ----
    case("shapeNotResource",
         "\n".join([index(shapes='<{c}:Book> "Book"'), book(), TITLE]),
         VALID, "text:shapes list item is not a resource"),
    case("targetClassMissing",
         "\n".join([index(), "<{c}:Book> sh:property " + TITLE_OCCURRENCE + " .", TITLE]),
         VALID, "has no sh:targetClass"),
    case("shapeEmpty",
         "\n".join([index(), "<{c}:Book> sh:targetClass ex:Book ."]),
         VALID, "has no field occurrences"),
    case("legacyShapeField",
         "\n".join([index(), book(extra="; idx:field <{c}:title> "), TITLE]),
         VALID, "uses legacy idx:field"),
    case("docIdFieldDiffers",
         "\n".join([index(shapes="<{c}:Book> <{c}:Film>"), book(),
                    '<{c}:Film> sh:targetClass ex:Film ; idx:docIdField "filmUri" ; sh:property ' + TITLE_OCCURRENCE + " .",
                    TITLE]),
         "\n".join([index(shapes="<{c}:Book> <{c}:Film>"), book(),
                    '<{c}:Film> sh:targetClass ex:Film ; idx:docIdField "uri" ; sh:property ' + TITLE_OCCURRENCE + " .",
                    TITLE]),
         "must share the same idx:docIdField"),
    case("nestedNotResource",
         "\n".join([index(), book(extra='; idx:nested "identifiers" '), TITLE]),
         nested_block(JOIN_BLOCK), "idx:nested must be a resource"),
    case("nestedSourceMissing",
         nested_block(ID_PROPERTIES), nested_block(JOIN_BLOCK),
         "is missing idx:joinPath (or idx:externalSource)"),
    case("nestedSourceRepeated",
         external(block_extra="; idx:joinPath ex:identifier"), external(),
         "has both idx:joinPath and idx:externalSource"),
    case("nestedPropertyMissing",
         nested_block("idx:joinPath ex:identifier"), nested_block(JOIN_BLOCK),
         "must define at least one idx:property occurrence"),
    case("joinPathUnsupported",
         nested_block("idx:joinPath [ sh:alternativePath ( ex:identifier ex:altIdentifier ) ] ; " + ID_PROPERTIES),
         nested_block("idx:joinPath ( ex:record ex:identifier ) ; " + ID_PROPERTIES),
         "idx:joinPath supports only"),
    case("externalNestedNameMissing",
         external(name=False), external(),
         "requires idx:nestedName"),
    case("externalWithProperty",
         external(block_extra="; idx:property [ idx:field <{c}:title> ; sh:path rdfs:label ]"), external(),
         "has both idx:externalSource and idx:property"),
    case("externalFormatInvalid",
         external(replace={"format": "idx:format idx:XlsxFile"}), external(),
         "Unknown idx:format"),
    case("externalLocationMissing",
         external(drop=("location",)), external(),
         "is missing idx:location"),
    case("externalColumnsMissing",
         external(drop=("column",), fields=""), external(),
         "declares no idx:column bindings"),
    case("externalSubjectColumnMissing",
         external(drop=("subject",)), external(),
         "requires idx:subjectColumn"),
    case("hierarchyNotList",
         hierarchy('"country"'), hierarchy("( <{c}:country> <{c}:state> )"),
         "idx:facetHierarchy must be an RDF list"),
    case("hierarchyTooShort",
         hierarchy("( <{c}:country> )"), hierarchy("( <{c}:country> <{c}:state> )"),
         "must have at least 2 levels"),
    case("hierarchyLevelUnknown",
         hierarchy("( <{c}:country> <{c}:region> )"), hierarchy("( <{c}:country> <{c}:state> )"),
         "references unknown canonical field IRI"),

    # ---- occurrence ----
    case("occurrenceNotResource",
         "\n".join([index(), book(TITLE_OCCURRENCE + ' , "title"'), TITLE]),
         VALID, "must be a resource"),
    case("occurrenceFieldMissing",
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ sh:path ex:subtitle ]"), TITLE]),
         VALID, "is missing idx:field"),
    case("pathAndSelf",
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path rdfs:label ; idx:self true ]"), TITLE]),
         VALID, "has both idx:self and sh:path"),
    case("pathMissing",
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:title> ]"), TITLE]),
         VALID, "is missing sh:path (or idx:self)"),
    case("selfNotTrue",
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:title> ; idx:self false ]"), TITLE]),
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:title> ; idx:self true ]"), TITLE]),
         "is false"),
    case("selfFieldType",
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:iri> ; idx:self true ]"), TITLE,
                    '<{c}:iri> idx:fieldName "iri" ; idx:fieldType idx:IntField .']),
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:iri> ; idx:self true ]"), TITLE,
                    '<{c}:iri> idx:fieldName "iri" ; idx:fieldType idx:KeywordField .']),
         "binds the focus node with idx:self"),
    case("occurrenceHasFieldData",
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path rdfs:label ; idx:facetable true ]"), TITLE]),
         VALID, "mixes occurrence data with canonical field metadata"),
    case("occurrenceConstraintRejected",
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path rdfs:label ; sh:minCount 1 ]"), TITLE]),
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path rdfs:label ; sh:datatype xsd:string ]"), TITLE]),
         "minCount"),
    case("pathUnsupported",
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path [ sh:zeroOrMorePath rdfs:label ] ]"), TITLE]),
         "\n".join([index(), book("[ idx:field <{c}:title> ; sh:path [ sh:alternativePath ( rdfs:label ex:title ) ] ]"),
                    TITLE]),
         "Unsupported SHACL path node"),
    case("stepNodeNotSingle",
         step("; sh:node <{c}:Other> ", more="<{c}:Other> sh:property [ sh:path ex:kind ; sh:minCount 1 ] ."),
         step(), "must have exactly one sh:node shape"),
    case("stepHasSelf",
         step("; idx:self true "), step(), "has idx:self"),
    case("stepConstraint",
         step("; sh:minCount 1 "),
         step(node_shape=COLLAR_SHAPE.replace("sh:hasValue ex:CollarId ]", "sh:hasValue ex:CollarId ; sh:minCount 1 ]")),
         "A step takes only sh:path and sh:node"),
    case("columnNameOrIndex",
         external(replace={"column": 'idx:column [ idx:columnName "value" ; idx:columnIndex 1 ; idx:field <{c}:value> ]'}),
         external(), "must set exactly one of idx:columnName or idx:columnIndex"),
    case("columnFieldMissing",
         external(replace={"column": 'idx:column [ idx:columnName "value" ]'}, fields=""),
         external(), "is missing idx:field"),
    case("columnPathOrSelf",
         external(replace={"column": 'idx:column [ idx:columnName "value" ; idx:field <{c}:value> ; sh:path ex:value ]'}),
         external(), "must not carry sh:path"),
    case("columnFieldType",
         external(replace={"column": 'idx:column [ idx:columnName "when" ; idx:field <{c}:when> ]'},
                  fields='<{c}:when> idx:fieldName "when" ; idx:fieldType idx:TemporalField ; idx:storeLiteralMetadata true .'),
         external(), "cannot be bound to an idx:column"),

    # ---- field ----
    case("fieldNameMissing",
         field("<{c}:title> idx:fieldType idx:TextField ."), VALID, "is missing idx:fieldName"),
    case("fieldTypeUnknown",
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:StringField .'), VALID, "Unknown idx:fieldType"),
    case("fieldHasOccurrenceData",
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField ; sh:path rdfs:label .'), VALID,
         "must not carry occurrence properties"),
    case("temporalMetadataMissing",
         field('<{c}:published> idx:fieldName "published" ; idx:fieldType idx:TemporalField .',
               "[ idx:field <{c}:published> ; sh:path ex:published ]"),
         field('<{c}:published> idx:fieldName "published" ; idx:fieldType idx:TemporalField ;'
               " idx:storeLiteralMetadata true .", "[ idx:field <{c}:published> ; sh:path ex:published ]"),
         "requires idx:storeLiteralMetadata true"),
    case("normalizerNotKeyword",
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:TextField ;'
               " idx:normalizer [ a text:LowerCaseKeywordAnalyzer ] ."),
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:KeywordField ;'
               " idx:normalizer [ a text:LowerCaseKeywordAnalyzer ] ."),
         "idx:normalizer is only valid on KEYWORD fields"),
    case("normalizerNotResource",
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:KeywordField ; idx:normalizer "lowercase" .'),
         field('<{c}:title> idx:fieldName "title" ; idx:fieldType idx:KeywordField ;'
               " idx:normalizer [ a text:LowerCaseKeywordAnalyzer ] ."),
         "must reference an analyzer resource"),
    case("analyzerTypeUnknown",
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ text:tokenized true ] .'),
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ a text:EdgeNGramAnalyzer ; text:tokenized true ] .'),
         "has no most specific type"),
    case("nGramSettingNotInteger",
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ a text:EdgeNGramAnalyzer ; text:minGram "two" ] .'),
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ a text:EdgeNGramAnalyzer ; text:minGram 2 ] .'),
         "For input string: \"two\""),
    case("localizedLanguageNotString",
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ a text:LocalizedAnalyzer ; text:language ex:English ] .'),
         field('<{c}:title> idx:fieldName "title" ; idx:analyzer [ a text:LocalizedAnalyzer ; text:language "en" ] .'),
         "text:language property must be a string"),
    case("fieldNameShared",
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:heading> ; sh:path ex:heading ]"), TITLE,
                    '<{c}:heading> idx:fieldName "title" ; idx:fieldType idx:TextField .']),
         "\n".join([index(), book(TITLE_OCCURRENCE + " , [ idx:field <{c}:heading> ; sh:path ex:heading ]"), TITLE,
                    '<{c}:heading> idx:fieldName "heading" ; idx:fieldType idx:TextField .']),
         "is claimed by two field IRIs"),
]


def definitions():
    """Every example as (rule, kind, index IRIs, Turtle), kind being "fail" or "pass"."""
    for entry in CASES:
        for kind in ("fail", "pass"):
            c = f"urn:example:case:{entry['rule']}:{kind}"
            yield (entry["rule"], kind, [i.replace("{c}", c) for i in entry["indexes"]],
                   PREFIXES + entry[kind].replace("{c}", c) + "\n")
