

## Rationale

NafsLogos is a deterministic, freestanding systems language whose surface syntax fuses Arabizi roots, Freudian structural frames, Greek ontological modifiers, and double-entry ledger discipline. A source file is a single entry ritual named by `marhabam ana <name> kaiva halok [ousia: mudir]`. The compiler pipeline is lexical normalization, recursive-descent parsing, semantic analysis, hypergraph construction, bytecode compilation, and execution or freestanding code generation.



The language treats computation as a bounded psychic economy. The `id` frame performs raw modular word arithmetic, the `ego` frame performs signed reconciliation, and the `superego` frame enforces exact division and budget headroom. Every value carries an ontology, so `pathos` is the only mutable ontology and `ananke` is never mutable. Ledger operations model allocation and settlement in double-entry form: `istithmar` debits and `tasfiya` credits. A program may not terminate while a daftar is unbalanced or while live allocations remain. Faults are named after the failure they represent, and `khatar` blocks catch, restructure, or re-raise them. The result is a compact language whose static checks, runtime checks, graph analysis, and generated code all agree on the same accounting facts.



## Lexical Structure

Words are normalized by lowercasing, converting `'` and `-` to `_`, collapsing repeated `_`, and applying Arabizi alias mapping. The canonical keywords are `marhabam`, `ana`, `kaiva`, `halok`, `nihaya`, `do`, `kan`, `sir`, `khazina`, `daftar`, `sharika`, `tijara`, `iza_kan`, `ilda_kan`, `ma_dama`, `thymos`, `telos`, `arbah`, `mashru`, `muqawala`, `raasmal`, `istithmar`, `tasfiya`, `iflas`, `khasara`, `inqisam`, `aporia`, `mudir`, `khatar`, `qal`, `nomos`, `theoria`, `dialogos`, `katharsis`, `syllogismos`, `kategoria`, `heteron`, `aletheia`, `logos`, `khaos`, `ethos`, `ousia`, `hyle`, `eidos`, `pathos`, `ananke`, `dynamis`, `energeia`, `hypokeimenon`, `morphe`, `kairos`, `chronos`, `entelecheia`, `sahih`, and `batil`. Aliases include `marhaban`, `kaan`, `siir`, `sharikah`, `tijarah`, `izakan`, `illakan`, `madama`, `thumos`, `nihayah`, `mashruu`, `muqawalah`, `rasmal`, `tasfiyah`, `iflaas`, `khasarah`, `inqisaam`, `khatr`, `qul`, `kayros`, `khronos`, `alethia`, `anagke`, `arbaah`, `mudeer`, `nomoi`, `theoriai`, `dialogoi`, `katharseis`, `syllogismoi`, `kategoriai`, `hetera`, `aporos`, `dynameis`, `energeiai`, `hypokeimenos`, `upokeimenon`, `morphai`, and `entelecheiai`.

Greek nouns that name a value shape are written in Latin letters and act as type aliases: `arithmos` is `int`, `gramma` is `str`, `logismos` is `bool`, and `kenon` is `void`. The plurals `arithmoi` and `grammata` resolve to the same types.

Each token records `line`, `col`, `index`, block `depth`, `bracket_depth`, and a `frame_hint`. The initial frame is `ego`; `sir id`, `sir ego`, and `sir superego` update the hint, and `nihaya` restores the enclosing frame hint. Brackets must match. Comments begin with `--` and run to end of line. Strings are single- or double-quoted and support `\n`, `\t`, `\r`, `\"`, `\'`, and `\\`. Integers are decimal or prefixed with `0x`/`0b`; underscores are ignored inside numeric text.



## Grammar

```ebnf
program        = separators, entry, separators, EOF ;
entry          = "marhabam", "ana", name, "kaiva", "halok",
                 "[", "ousia", ":", "mudir", "]" ,
                 { separator | statement }, "nihaya" ;
block          = "do", { separator | statement }, "nihaya" ;
indented       = ":", { separator | statement } ;

statement      = frame_shift | sharika | daftar | state | ledger_op
               | budget | muqawala | mashru | control | loop | khatar
               | telos | aletheia | say | fault_raise | tijara
               | nomos | theoria | dialogos | katharsis | syllogismos
               | assignment | expression_stmt ;

frame_shift    = "sir", frame, [ "kairos", "=", expression ] ;
frame          = "id" | "ego" | "superego" ;
sharika        = "sharika", name, block ;
daftar         = [ "kan" ], "daftar", name, [ ":", ontology ],
                 block ;
state          = ( "kan" | "khazina" ), name, [ ontology ],
                 [ type ], [ "=", expression ] ;
ledger_op      = "istithmar", [ ontology ], expression,
                 ( "->", name, ".", ( "debit" | "credit" )
                 | ",", [ "daftar" ], name )
               | "tasfiya", "(", [ name, "," ], [ "daftar" ], name, ")" ;
budget         = "raasmal", expression ;
muqawala       = "muqawala", name, "(", [ params ], ")",
                 "telos", "arbah", type, block ;
params         = param, { ",", param } ;
param          = [ "ethos" ], name, [ ":", [ ontology ], type ]
               | [ "ethos" ], name, [ ontology ], [ type ] ;
mashru         = "mashru", name, "(", [ "muqawala", name,
                 { ",", "muqawala", name } ], ")", block ;
control        = "iza_kan", expression, ( block | indented ),
                 [ "ilda_kan", ( block | indented ) ] ;
loop           = ( "ma_dama" | "thymos" ), expression, ",", "kairos",
                 "=", expression, ( block | indented ) ;
khatar         = "khatar", [ fault_kind ],
                 ( block | [ "->" ], statement,
                   { ";", statement } ) ;
telos          = "telos", "arbah", expression ;
aletheia       = "aletheia", expression ;
say            = "qal", expression, { ",", expression } ;
fault_raise    = "iflas" | "khasara", [ string ] | "inqisam", [ string ]
               | "aporia", [ string ] ;
tijara         = "tijara", [ expression ], ( block | indented ) ;
nomos          = "nomos", expression, [ ",", string ] ;
theoria        = "theoria", expression, { ",", expression } ;
dialogos       = "dialogos", [ "(" ], name, [ ")" ] ;
katharsis      = "katharsis", [ "(" ], name, [ ")" ] ;
syllogismos    = "syllogismos", "do",
                 { separator | branch }, [ separator, heteron ],
                 separator, "nihaya" ;
branch         = "kategoria", expression, "do",
                 { separator | statement }, "nihaya" ;
heteron        = "heteron", "do", { separator | statement }, "nihaya" ;
assignment     = name, ( "=" | "~=" ), expression ;
expression_stmt = expression ;

expression     = unary, { binary_op, expression } ;
unary          = ( "-" | "!" | "~" | "khaos" ), unary | postfix ;
postfix        = primary, { ".", name | "(", [ arguments ], ")" } ;
arguments      = argument, { ",", argument } ;
argument       = [ name, "=" ], expression ;
primary        = integer | string | "sahih" | "batil" | "true" | "false"
               | name | "(", expression, ")" ;

binary_op      = "->" | "||" | "&&" | "==" | "!=" | "~=" | "<" | "<="
               | ">" | ">=" | "+" | "-" | "*" | "/" ;
separator      = NEWLINE | ";" ;
fault_kind     = "iflas" | "khasara" | "inqisam" | "aporia" ;
ontology       = "ousia" | "hyle" | "eidos" | "logos" | "pathos"
               | "ethos" | "telos" | "ananke" | "kairos" | "chronos"
               | "entelecheia" | "aletheia" | "khaos" | "dynamis"
               | "energeia" | "hypokeimenon" | "morphe" ;
type           = name | "arithmos" | "gramma" | "logismos" | "kenon" ;
name           = IDENT | STRING | keyword-name ;
```

Precedence from lowest to highest is `->`, `||`, `&&`, `== != ~=`, `< <= > >=`, `+ -`, `* /`. Unary operators bind tighter than binary operators. Calls and field access bind tighter than unary operators.



The initial frame is `ego`. A `sir` statement within a block selects a frame for the remainder of that block; leaving the block restores the previous frame. Sema records every operator site with its active frame. All arithmetic operands must be numeric. `logos(x)` requires one numeric argument and yields `bool`. `chronos(x)` and `entelecheia(x)` yield the type of their single argument. Named arguments must match contract parameter names; positionals fill parameters from left to right; a parameter with ontology `ananke` may be omitted.

Contracts are `muqawala` blocks containing `aletheia` invariants. A `mashru` declares the contracts it obeys. Its parameter set is the union of contract parameter sets, and all contracts must agree on return type and parameter types. Every declared return value must be produced by `telos arbah`. A function with non-`void` return type must contain a `telos arbah`. Contract invariants are checked before the function body executes.

State is introduced by `kan` or `khazina`. `kan` is mutable unless its ontology is `ananke`; `khazina` is persistent and immutable. `pathos` is the only ontology accepted by `~=`. Assignment to `ananke` or persistent state is rejected with `E_SEMA_ANANKE`. `khaos` dereference is permitted only in the `id` frame and is rejected with `E_SEMA_KHAOS` elsewhere. Access to unknown daftar fields is rejected with `E_SEMA_LEDGER`.



`kan` and `khazina` accept four further Greek ontologies:

| Ontology | Meaning | Rule |
| --- | --- | --- |
| `dynamis` | potential | must be numeric; mutable |
| `energeia` | actuality | immutable; needs an initial value |
| `hypokeimenon` | substrate | mutable; may not shadow an outer state |
| `morphe` | form | immutable; needs an initial value |

Only `pathos` accepts `~=`. Assigning to `energeia` or `morphe` raises `E_SEMA_MORPHE`. A missing initial value raises the same code. A non-numeric `dynamis` raises `E_SEMA_DYNAMIS`. A shadowing `hypokeimenon` raises `E_SEMA_HYPOKEIMENON`.



`nomos <expr> [ , string ]` is a runtime law. A false condition raises `aporia` with the given message. Static analysis rejects a literal false law with `E_SEMA_NOMOS`.

`theoria <expr>, ...` writes `theoria <value>` for each value. It is separate from `qal`, which writes `qal <value>`, so a reader can tell a law trace from output.

`dialogos <name>` reads one line from the simulator input stream into existing mutable `pathos` state. For `int` state the line must parse as an integer. Freestanding C has no input stream, so `build-c` rejects `dialogos`. The VM raises `aporia` when no input stream exists.

`katharsis <name>` settles one daftar at once: `credit` becomes `debit` and `live` becomes `0`.

`syllogismos` is a reasoning chain. Each `kategoria <expr>` branch runs when its condition is true. The optional `heteron` branch runs when no branch matches. The chain compiles to ordered conditionals, so the first true branch wins.



## Operator Matrix

| Operator | id frame | ego frame | superego frame |
| --- | --- | --- | --- |
| `+` | unsigned 64-bit wrap | signed addition | signed addition |
| `-` | unsigned 64-bit wrap | signed subtraction | signed subtraction; a negative result whose magnitude exceeds the current `raasmal` raises `iflas` |
| `*` | unsigned 64-bit wrap | signed multiplication | signed multiplication; a result above the current `raasmal` raises `iflas` |
| `/` | unsigned division | signed division | exact division only; remainder or zero divisor raises `inqisam` |
| `>` | unsigned comparison | signed comparison | predicate when used as a guard; otherwise false raises `iflas` and true yields `1` |
| `<` `<=` `>=` | unsigned comparison | signed comparison | signed comparison |
| `==` `!=` | value equality | value equality | value equality |
| `~=` | rejected unless the left side is mutable `pathos` state | same | same |
| `->` | right operand | right operand | right operand; used for ledger targets and khatar routing |

`khaos` is a unary operator, not a binary operator. It passes its operand through unchanged only in the `id` frame. `!` negates a truth value. Unary `-` follows the same frame rules as binary subtraction.



## Ledger Invariants

A `daftar` opens with `debit = 0`, `credit = 0`, and `live = 0`. For every `istithmar` into `.debit`, the amount is non-negative, the active company budget is checked first, and on success the amount is added to both `debit` and `live`. For every `istithmar` into `.credit`, the amount is added to `credit` and is subtracted from `live`, clamped at zero. `tasfiya(d)` sets `credit = debit` and `live = 0`. At every company seal and at program exit, each reachable daftar must satisfy:

```text
debit == credit
live == 0
```

A seal that observes unequal debit and credit, or a non-zero live allocation, raises `iflas`. Static analysis folds literal debit and credit amounts; loops multiply literal amounts by their `kairos` limit when that limit is literal; non-literal amounts mark the ledger dynamic. Dynamic ledgers defer the balance proof to the runtime. `raasmal` sets the current frame budget. A debit whose accumulated spend would exceed the active budget raises `iflas` before mutating the ledger. `thymos` loops raise `iflas` when the strict limit is exhausted while the condition remains true; `ma_dama` loops settle silently at their limit.



## Fault Taxonomy

| Fault | Code family | Meaning | Recovery |
| --- | --- | --- | --- |
| `inqisam` | `E_SEMA_INQISAM`, `E_SEMA_KHAOS`, `E_SEMA_FRAME`, `E_SEMA_CONTRACT`, `E_SEMA_ALETHEIA` | frame, type, contract, invariant, or exactness violation | catchable by `khatar inqisam` or `khatar` |
| `khasara` | `E_SEMA_KHASARA` | recoverable loss raised explicitly | catchable by `khatar khasara` or `khatar` |
| `iflas` | `E_SEMA_IFLAS`, `E_SEMA_BUDGET` | budget exhaustion, unbalanced ledger, or live allocation at seal | catchable by `khatar iflas` or `khatar` |
| `aporia` | `E_SEMA_APORIA`, `E_SEMA_NOMOS`, `E_SEMA_DIALOGOS` | unproven law, failed recognition, or missing dialogue input | catchable by `khatar aporia` or `khatar` |

`khatar <kind> do ... nihaya` registers a handler for the named fault kind; `khatar` without a kind or with `*` catches any fault. `khatar <kind> -> statement; statement` registers an inline handler. The handler may settle ledgers, switch frames, raise another fault, or re-raise the caught kind. An uncaught fault terminates execution with status `fault`, prints `fault <kind> <message>`, and makes the process exit non-zero. Lexical failures use `E_LEX_*`, parse failures use `E_PARSE_*`, and semantic failures use `E_SEMA_*`.



The VM executes a stack bytecode with `ritual`, `stmt`, `frame_push`, `frame_pop`, `push`, `pop`, `load`, `state_decl`, `store`, `field_load`, `field_get`, `binop`, `unop`, `truth`, `budget_check`, `raasmal`, `ledger_decl`, `ledger_debit`, `ledger_credit`, `company_enter`, `company_exit`, `function_exit`, `tijara_enter`, `tijara_exit`, `kairos_begin`, `kairos_check`, `kairos_tick`, `kairos_end`, `assert_aletheia`, `say`, `nomos`, `theoria`, `dialogos`, `ledger_katharsis`, `fault_raise`, `handler_push`, `handler_return`, `call`, `return`, `result`, and `halt`. A caught fault resumes at the next statement marker with a cleared operand stack. Ledger validation runs at company exit and at program exit; the latter prints `nihaya clean` only when every ledger seals.



The semantic hypergraph contains ritual, sharika, daftar, state, operation, contract, mashru, call, param, fault, telos, aletheia, budget, nomos, theoria, dialogos, katharsis, and syllogismos nodes. A `nomos` node carries an obligation edge to an `aporia` fault node, and a `katharsis` node carries an obligation edge to its ledger. Edges are classified as `exec`, `contains`, `declare`, `dependency`, `call`, `signature`, `obligation`, or `declared`. Edge and node ordering is lexical. Dependency, call, signature, and obligation edges propagate ledger-balance, contract, invariant, and fault obligations to their sources to a fixed point. Cycle detection uses deterministic DFS and canonical rotation. Reachability starts at `ritual` and follows `exec`, `call`, `dependency`, and `signature` edges; budget nodes are excluded from unreachable reports. A static ledger whose `balanced` property is false and whose amounts are literal is reported as a leak.



## Examples








### Example: hello_ritual.nafs

```nafs
marhabam ana nura kaiva halok [ousia: mudir]
sir ego
kan shahada pathos int = 3
qal "ahlan"
qal shahada
sir id
kan ruh khaos int = khaos 41
qal ruh + 1
sir superego
qal shahada * 2
telos arbah shahada + 2
nihaya
```

Expected VM output:

```text
ritual nura ousia=mudir
frame ego
state shahada=3
qal ahlan
qal 3
frame id
state ruh=41
qal 42
frame superego
qal 6
arbah 5
nihaya clean
```



### Example: frame_duality.nafs

```nafs
marhabam ana hikma kaiva halok [ousia: mudir]
sir id
qal "id"
qal 2 - 5
qal 7 / 2
qal 7 > 2
sir ego
qal "ego"
qal 2 - 5
qal 7 / 2
qal 7 > 2
sir superego
qal "superego"
qal 8 / 2
qal 8 > 2
qal 3 - 1
sir ego
telos arbah 0
nihaya
```

Expected VM output:

```text
ritual hikma ousia=mudir
frame id
qal id
qal 18446744073709551613
qal 3
qal 1
frame ego
qal ego
qal -3
qal 3
qal 1
frame superego
qal superego
qal 4
qal 1
qal 2
frame ego
arbah 0
nihaya clean
```



### Example: greek_ontology.nafs

```nafs
marhabam ana sophia kaiva halok [ousia: mudir]
kan morph ousia int = 1
kan matter hyle int = 2
kan shape eidos int = 3
kan ratio logos int = 4
kan desire pathos int = 5
kan custom ethos int = 6
kan aim telos int = 7
kan need ananke int = 8
kan moment kairos int = 9
kan time chronos int = 10
kan actuality entelecheia int = 11
kan truth aletheia int = 12
kan potency dynamis = 13
kan act energeia = 14
kan substrate hypokeimenon = 15
kan image morphe = 16
sir id
kan abyss khaos int = khaos 13
qal abyss
sir ego
qal logos(morph + matter + shape + ratio + desire + custom + aim + need + moment + time + actuality + truth)
qal chronos(5 + 6)
qal entelecheia(7 * 2)
theoria potency, act, substrate, image
aletheia morph == 1
telos arbah 12
nihaya
```

Expected VM output:

```text
ritual sophia ousia=mudir
state morph=1
state matter=2
state shape=3
state ratio=4
state desire=5
state custom=6
state aim=7
state need=8
state moment=9
state time=10
state actuality=11
state truth=12
state potency=13
state act=14
state substrate=15
state image=16
frame id
state abyss=13
qal 13
frame ego
qal 1
qal 11
qal 14
theoria 13
theoria 14
theoria 15
theoria 16
arbah 12
nihaya clean
```



### Example: muqawala_mashru.nafs

```nafs
marhabam ana qadi kaiva halok [ousia: mudir]
muqawala adl(ethos n: pathos int, ethos floor: ananke int) telos arbah int do
    aletheia n > floor
nihaya
mashru nasib(muqawala adl) do
    raasmal 128
    kan total pathos int = n
    kan step pathos int = 0
    ma_dama total > floor kairos=4 do
        total ~= total - 1
        step ~= step + 1
    nihaya
    qal step
    telos arbah total + floor
nihaya
qal nasib(n=9, floor=4)
qal nasib(n=12, floor=7)
telos arbah 0
nihaya
```

Expected VM output:

```text
ritual qadi ousia=mudir
mashru nasib enter
raasmal 128
state total=9
state step=0
kairos ma_dama:9 tick 1/4
kairos ma_dama:9 tick 2/4
kairos ma_dama:9 tick 3/4
kairos ma_dama:9 tick 4/4
kairos ma_dama:9 settle 4/4
qal 4
mashru nasib arbah 9
qal 9
mashru nasib enter
raasmal 128
state total=12
state step=0
kairos ma_dama:9 tick 1/4
kairos ma_dama:9 tick 2/4
kairos ma_dama:9 tick 3/4
kairos ma_dama:9 tick 4/4
kairos ma_dama:9 settle 4/4
qal 4
mashru nasib arbah 15
qal 15
arbah 0
nihaya clean
```



### Example: iflas_khatar.nafs

```nafs
marhabam ana haris kaiva halok [ousia: mudir]
sharika "khazna" do
    raasmal 10
    kan daftar hisab : eidos do
        khatar iflas do
            qal "caught iflas"
            raasmal 32
        nihaya
        istithmar hyle 9 -> hisab.debit
        istithmar hyle 15 -> hisab.debit
        tasfiya(hisab)
    nihaya
    qal "sealed"
nihaya
khatar khasara -> qal "caught khasara"
khasara "planned loss"
qal "after khasara"
telos arbah 7
nihaya
```

Expected VM output:

```text
ritual haris ousia=mudir
sharika khazna enter
raasmal 10
daftar hisab opened
ledger hisab istithmar debit=9 credit=0 live=9
khatar iflas caught
qal caught iflas
raasmal 32
ledger hisab tasfiya debit=9 credit=9 live=0
qal sealed
sharika khazna seal hisab:9/9/0
khatar khasara caught
qal caught khasara
qal after khasara
arbah 7
nihaya clean
```



### Example: sharika_ledger.nafs

```nafs
marhabam ana daftari kaiva halok [ousia: mudir]
sharika "bayt" do
    raasmal 100
    kan daftar kitab : eidos do
        istithmar hyle 10 -> kitab.debit
        istithmar hyle 20 -> kitab.debit
        istithmar eidos 5 -> kitab.credit
        istithmar eidos 15 -> kitab.credit
        qal kitab.debit
        qal kitab.credit
        qal kitab.balance
        qal kitab.live
        tasfiya(kitab)
    nihaya
    sharika "suq" do
        raasmal 40
        kan daftar safqa : eidos do
            istithmar hyle 12 -> safqa.debit
            istithmar hyle 12 -> safqa.credit
            qal safqa.live
        nihaya
    nihaya
    qal "outer seal"
nihaya
telos arbah 0
nihaya
```

Expected VM output:

```text
ritual daftari ousia=mudir
sharika bayt enter
raasmal 100
daftar kitab opened
ledger kitab istithmar debit=10 credit=0 live=10
ledger kitab istithmar debit=30 credit=0 live=30
ledger kitab tasfiya debit=30 credit=5 live=25
ledger kitab tasfiya debit=30 credit=20 live=10
qal 30
qal 20
qal 10
qal 10
ledger kitab tasfiya debit=30 credit=30 live=0
sharika suq enter
raasmal 40
daftar safqa opened
ledger safqa istithmar debit=12 credit=0 live=12
ledger safqa tasfiya debit=12 credit=12 live=0
qal 0
sharika suq seal safqa:12/12/0
qal outer seal
sharika bayt seal kitab:30/30/0
arbah 0
nihaya clean
```



### Example: prosopon_law.nafs

```nafs
marhabam ana kriti kaiva halok [ousia: mudir]
kan metron arithmos = 40
kan orexis pathos arithmos = 6
kan dynami dynamis = 3
kan eikona morphe = 7
sir ego
nomos orexis > 5, "orexis must stay above five"
theoria metron, "measured"
syllogismos do
    kategoria orexis > 10 do
        qal "deep"
    nihaya
    kategoria orexis > 5 do
        qal "middle"
    nihaya
    heteron do
        qal "shallow"
    nihaya
nihaya
sharika "tameion" do
    raasmal 50
    kan daftar logistis : eidos do
        istithmar hyle 10 -> logistis.debit
        istithmar hyle 10 -> logistis.debit
        istithmar eidos 20 -> logistis.credit
        katharsis logistis
        qal logistis.balance
    nihaya
nihaya
khatar aporia do
    qal "aporia caught"
nihaya
aporia "deliberate doubt"
telos arbah dynami + eikona
nihaya
```

Expected VM output:

```text
ritual kriti ousia=mudir
state metron=40
state orexis=6
state dynami=3
state eikona=7
frame ego
theoria 40
theoria measured
qal middle
sharika tameion enter
raasmal 50
daftar logistis opened
ledger logistis istithmar debit=10 credit=0 live=10
ledger logistis istithmar debit=20 credit=0 live=20
ledger logistis tasfiya debit=20 credit=20 live=0
ledger logistis katharsis debit=20 credit=20 live=0
qal 0
sharika tameion seal logistis:20/20/0
khatar aporia caught
qal aporia caught
arbah 10
nihaya clean
```
