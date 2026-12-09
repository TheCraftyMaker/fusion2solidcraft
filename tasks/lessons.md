# Lessons

## Broken source data: report it, do not work around it

- **Pattern:** I proposed to skip a broken Fusion feature (Extrude42) when it seemed to have no effect.
- **Rule:** A converter does not repair or skip broken source data. It refuses the input and reports each
  broken item to the user who started the run: the item, its position and the source tool's error text.
  The user repairs the source in its own tool.
