; NodeLang syntax highlighting using tree-sitter-rust grammar nodes

; Comments
(line_comment) @comment
(block_comment) @comment

; Strings & escapes
(string_literal) @string
(escape_sequence) @string.escape

; Numbers & booleans
(integer_literal) @number
(float_literal) @number
(boolean_literal) @constant

; Keywords
[
  "fn"
  "let"
  "if"
  "else"
  "for"
  "in"
  "return"
] @keyword

; NodeLang 'create' keyword & constants
((identifier) @keyword
  (#eq? @keyword "create"))

((identifier) @constant.builtin
  (#any-of? @constant.builtin
    "PI" "pi" "TAU" "null" "True" "False"
    "expand" "grid" "line" "stack" "wall" "circle" "spiral" "hex" "scatter" "terrain" "cube_grid"))

; 3D Primitives
((identifier) @type.builtin
  (#any-of? @type.builtin "cube" "sphere" "cylinder" "cone" "pyramid" "plane"))

; Transforms, scene, math & utility builtins
((identifier) @function.builtin
  (#any-of? @function.builtin
    "move" "translate" "rotate" "scale" "name" "color" "material" "merge" "group" "export" "load" "info"
    "template" "pub" "import" "clone" "count" "area"
    "sin" "cos" "tan" "sqrt" "abs" "min" "max" "floor" "ceil" "round" "pow" "rad" "deg"
    "print" "println" "str" "int" "float" "len" "push" "range"))

; Function declarations & calls
(function_item
  name: (identifier) @function)
(call_expression
  function: (identifier) @function)

; Named arguments & fields
(field_identifier) @property

; Identifiers (fallback)
(identifier) @variable

; Operators & punctuation
[
  "->"
  ".."
  "..="
  "+"
  "-"
  "*"
  "/"
  "%"
  "="
  "=="
  "!="
  "<"
  "<="
  ">"
  ">="
  "&&"
  "||"
  "!"
] @operator

[
  "("
  ")"
  "["
  "]"
  "{"
  "}"
  ","
  ":"
  ";"
] @punctuation.delimiter
