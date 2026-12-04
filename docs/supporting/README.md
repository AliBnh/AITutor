# Project documentation

- `../cahier_des_charges.pdf`: requirements, embedded diagrams and audit qualifications.
- `../dev_workflowl.md`: implementation workflow.
- `CLASS DIAG.puml` and `UCD.puml`: editable UML masters with PNG/SVG exports.
- `ARCHITECTURE.drawio`: editable architecture; SVG, PNG and PDF exports accompany it.
- `SEQUENCE DIAGRAMS/`: twelve editable PlantUML sequences and their exports.
- `SEQUENCE DIAGRAMS.pdf`: combined sequence reference.
- `AUDIT.md`: corrections and unresolved model decisions. Read before implementation.
- `main.pdf`: historical initial proposal; not a current requirements authority.

The class layout preserves the agreed model. The requested use-case labels `extends` / `includes` are nonstandard display wording; UML defines `extend` / `include`.

The documentation is organized for development, but the retained model constraints in AUDIT.md still need resolution. Generated exports should be rebuilt whenever their corresponding editable source changes.


Read [HANDOFF.md](HANDOFF.md) for the approved implementation contracts and delivery gates. [AUDIT.md](AUDIT.md) records frozen-diagram differences.
