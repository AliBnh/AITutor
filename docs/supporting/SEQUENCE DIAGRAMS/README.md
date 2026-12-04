# Main sequence diagrams

Each numbered diagram has editable PlantUML, SVG and PNG exports. SD01-10 cover authentication, curriculum, hints, surrender, submission, AI grading, clarification, mastery, publication and pedagogical administration. SD11 adds professor review and SD12 account administration from the supplied UML revision.

Public calls pass through Nginx and Spring Cloud Gateway even when omitted for readability. Solid closed arrows are synchronous calls, dashed arrows are responses, and open arrows denote asynchronous events. Guards, loops, optional paths and critical regions describe conditional and serialized behaviour. A critical region is a design constraint, not a claim of a distributed database transaction.

The cahier des charges supplies business rules. Outbox relays, revision registration and retry commands refine those rules into proposed service interactions; their internal endpoint names are conceptual. Professor review uses the same evidence, revision and finalization rules as AI grading. Rubric versions mean versioned exercise scoring criteria; the supplied class model has no separate Rubric entity.

The supplied class and use-case PlantUML retain the supplied semantics (layout and requested use-case wording may change), including mandatory suspended-by links, mandatory dependent-skill multiplicity and unspecified Exercise-Professor multiplicity. These constraints require attention during implementation; they have not been silently corrected.

PlantUML notation reference: https://plantuml.com/sequence-diagram

Render using Java and PlantUML 1.2025.10, with PLANTUML_LIMIT_SIZE=20000. Run `java -jar plantuml.jar -tsvg "*.puml"` and repeat with `-tpng`.
