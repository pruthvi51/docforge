"""
Topological Sort DAG Compiler and Executor for DocForge Extraction Pipelines.

Validates step uniqueness, checks for unknown dependency references, deduplicates
dependency edges, detects cycles via Kahn's algorithm, and compiles executable DAGs.
"""
from collections import deque
from typing import Any, Callable, Dict, List, Mapping, Optional

from docforge.models.spec import ExtractionPipelineSpec, PipelineStep, StepType

StepHandler = Callable[[PipelineStep, Dict[str, Any]], Any]


def compile_execution_order(spec: ExtractionPipelineSpec) -> List[str]:
    """
    Validate and topologically sort pipeline steps.

    Raises:
        ValueError: If duplicate step_ids exist, an unknown dependency is referenced,
            or a cycle is present in the dependency graph.
    """
    step_map: Dict[str, PipelineStep] = {}
    for step in spec.steps:
        if step.step_id in step_map:
            raise ValueError(f"Duplicate step_id '{step.step_id}' in extraction pipeline!")
        step_map[step.step_id] = step

    in_degree: Dict[str, int] = {}
    graph: Dict[str, List[str]] = {sid: [] for sid in step_map}

    for step in spec.steps:
        deduped_deps = list(dict.fromkeys(step.depends_on))
        for dep in deduped_deps:
            if dep not in step_map:
                raise ValueError(
                    f"Unknown dependency '{dep}' referenced by step '{step.step_id}'!"
                )
            if dep == step.step_id:
                raise ValueError(
                    f"Cyclic dependency detected in extraction pipeline (self-dependency on '{dep}')!"
                )
            graph[dep].append(step.step_id)
        in_degree[step.step_id] = len(deduped_deps)

    queue: deque[str] = deque(sid for sid, deg in in_degree.items() if deg == 0)
    order: List[str] = []

    while queue:
        curr = queue.popleft()
        order.append(curr)
        for nxt in graph[curr]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(spec.steps):
        unresolved = [sid for sid, deg in in_degree.items() if deg > 0]
        raise ValueError(
            f"Cyclic dependency detected in extraction pipeline involving steps: {unresolved}!"
        )
    return order


class CompiledDAGPipeline:
    """Executable DAG compiled from an ExtractionPipelineSpec."""

    def __init__(
        self,
        spec: ExtractionPipelineSpec,
        handlers: Optional[Mapping[StepType, StepHandler]] = None,
    ) -> None:
        self.spec = spec
        self.execution_order = compile_execution_order(spec)
        self._step_map: Dict[str, PipelineStep] = {s.step_id: s for s in spec.steps}
        self._handlers: Dict[StepType, StepHandler] = dict(handlers or {})

    def register_handler(self, step_type: StepType, handler: StepHandler) -> None:
        """Register or replace an execution handler for a StepType."""
        self._handlers[step_type] = handler

    def execute(self, initial_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute all DAG steps in compiled topological order."""
        context: Dict[str, Any] = dict(initial_context or {})
        context["pipeline_id"] = self.spec.pipeline_id
        context["confidence_threshold"] = self.spec.confidence_threshold
        context["target_entities"] = list(self.spec.target_entities)
        context["execution_order"] = list(self.execution_order)
        step_outputs: Dict[str, Any] = {}

        for step_id in self.execution_order:
            step = self._step_map[step_id]
            handler = self._handlers.get(step.step_type)
            if handler is None:
                raise KeyError(
                    f"No handler registered for step_type '{step.step_type.value}' (step '{step_id}')"
                )
            result = handler(step, context)
            step_outputs[step_id] = result

        context["step_outputs"] = step_outputs
        return context


def compile_pipeline(
    spec: ExtractionPipelineSpec,
    handlers: Optional[Mapping[StepType, StepHandler]] = None,
) -> CompiledDAGPipeline:
    """Compile an ExtractionPipelineSpec into an executable CompiledDAGPipeline."""
    return CompiledDAGPipeline(spec=spec, handlers=handlers)
