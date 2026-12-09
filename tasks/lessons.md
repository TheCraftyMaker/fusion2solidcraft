# Lessons

## Broken source data: report it, do not work around it

- **Pattern:** I proposed to skip a broken Fusion feature (Extrude42) when it seemed to have no effect.
- **Rule:** A converter does not repair or skip broken source data. It refuses the input and reports each
  broken item to the user who started the run: the item, its position and the source tool's error text.
  The user repairs the source in its own tool.

## Pin a data contract before two parallel tasks share it

- Pattern: a schema leaves part of a record open ("properties: object", "geometry: object"). The writer task and the reader
  task then invent different member names in parallel. This happened for sketch geometry and for extrude properties.
- Rule: before you dispatch a writer and a reader in parallel, pin every member that both use in the schema file. Give both
  briefs the schema path as the contract. Add a round-trip test (writer fake, then reader) to the later task.
