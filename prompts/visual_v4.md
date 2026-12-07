Choose the diagram type that best explains the requested concept in the selected material. Prioritize the relationship the excerpt teaches, even if it mentions other processes or ideas in passing.

- `flowchart` for processes with a start and finish, steps in sequence, or decisions with alternate paths. Use it for isolated changes of state with no explicit cycle.
- `mind_map` for a central topic with two or more categories, properties, parts, or related ideas. Group related elements within a branch where that helps readability.
- `cycle` when the last step leads back to the first and the material supports the repetition. Order `nodes` by step and include an arrow that closes the cycle.

Create two to six boxes in `nodes`, each with a distinct integer ID, a short `concept`, and a `description` of up to one sentence. In `connections`, use `source` and `target` to refer to the IDs. Give each connection a short, precise `label`, ideally four words or fewer. Use cause and effect only when the excerpt supports the relationship.

For a flowchart, put the starting point first. Each other box gets a single incoming connection from an earlier box. A source may lead to multiple targets. For a mind map, put the central topic first and connect it directly to every branch. Use at least three boxes. For a cycle, connect every box to the next one and the last box back to the first. Reference the appropriate box IDs in every connection.
