# Research Background: Code as Agent Harness

The repository includes a short paper, `paper/main.tex`, titled "Code as Agent Harness: A Compositional Execution-State Management System for Long-Horizon Agentic Code Generation". It is a design write-up. It reports no measurements, and the code has no benchmark.

## The problem

A code-writing agent often works in steps, and later steps use names that earlier steps created. When one step fails and is patched, a plain loop runs every step again, including the ones that already succeeded. If the agent knew which names each step reads and writes, it could run again only the patched step and the steps that depend on it.

## The idea implemented here

1. Parse each step with `ast` and record the names it reads and writes.
2. Link each step to the last earlier step that wrote a name it reads. The links form a directed graph, the execution state graph.
3. Run steps in one shared namespace and store status, outputs, stdout and stderr on each node.
4. On a failure, read the exception back to the failing line and the earlier steps that wrote the names on it.
5. After a patch, list the steps that are stale, pending or failed, in dependency order.

Each of these is in `src/agent_harness/`; see [Architecture](architecture.md).

## Related approaches

- Workflow schedulers such as Apache Airflow and Prefect run dependency graphs of tasks. Their nodes are tasks declared by a person, not code written by a model.
- Build systems such as Bazel and Nix skip work whose inputs have not changed, using content hashes (Dolstra, "Nix: A Safe and Policy-Free System for Software Deployment", LISA 2004). The node ids here also contain a hash of the step's source, but the library does not skip a step by comparing hashes; it uses the status field.
- Notebook environments keep a shared namespace across cells and have the same stale-state problem.
- Agent loops that feed errors back to the model include Reflexion (Shinn et al., 2023), ReAct (Yao et al., 2023) and Self-Refine (Madaan et al., 2023). They do not by themselves track which steps depend on which.
- Program dependence graphs (Ferrante, Ottenstein and Warren, "The program dependence graph and its use in optimization", ACM TOPLAS 9(3), 1987) are the compiler-side form of the same idea.

No comparison with any of these was run for this repository.

## What is not established

- How much re-execution the replay list saves on real agent runs. Nothing was measured.
- Whether name-level dependencies are accurate enough on real agent code. They do not follow `eval`, dynamic attribute access, mutation through aliases, or state outside the Python namespace such as files and databases.
- Whether the patches an LLM returns are better than a full regeneration. The LLM path was not evaluated.
