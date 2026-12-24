# common

`kicad_blocks/` is the code every template uses. Its `__init__.py` says what is in which file and which names to import. It has no scripts to run.

| You need | Use |
|---|---|
| a part from gigalib, with its ratings | `cap()`, `any_cap()` (also tantalums), `find_c0g()` for a value in pF, `inductor()`, `resistor()` |
| a crystal, an oscillator or any other gigalib part | `part()`, with its fields as text; `library_part()` for one of a named category, such as an LDO |
| a symbol from a KiCad library file | `library_symbol()`, and `library_pins()` for its pins |
| a symbol of our own | `lib_symbol()` |
| to place symbols and wires | `Sheet` |
| a new regulator | subclass `Regulator`: net names, dividers, voltage and thermal checks |
| any other template | subclass `Block`: summary, schematic, clipboard, files |
| a command line | `main()`; it builds the options from the fields of the dataclass |

Every template depends on this folder. After a change, regenerate all examples and look at the diff.
