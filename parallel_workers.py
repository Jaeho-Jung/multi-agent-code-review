import operator

from typing_extensions import TypedDict
from typing import Annotated

from langgraph.graph import END, START, StateGraph


class Bug(TypedDict):
    bug: str

class WorkerResult(TypedDict):
    task_id: str
    status: str
    bugs: list[Bug]
    errors: list[str]

class JudgeResult(TypedDict):
    num_success_task: int
    ids_failed_task: list[str]
    bugs: list[Bug]
    status: str

def append_bugs(left: list[Bug], right: list[Bug]) -> list[Bug]:
    return left + right

def append_results(left: list[WorkerResult], right: list[WorkerResult]) -> list[WorkerResult]:
    return left + right

class State(TypedDict):
    results: Annotated[list[WorkerResult], append_results]
    judge_result: JudgeResult

def worker_a(state: State):
    return {
        "results": [{
            "task_id": "C",
            "status": "Success",
            "bugs": [{"bug": "bug_1"}],
            "errors": [],
        }]
    }

def worker_b(state: State):
    return {
        "results": [{
            "task_id": "C",
            "status": "Success",
            "bugs": [{"bug": "bug_2"}],
            "errors": [],
        }]
    }

def worker_c(state: State):
    try:
        raise TimeoutError()
    except TimeoutError:
        return {
            "results": [{
                "task_id": "C",
                "status": "Failed",
                "bugs": [{"bug": "bug_3"}],
                "errors": ["TimeoutError"],
            }]
        }

def judge(state: State):
    num_success_task = 0
    status = "Failed"
    ids_failed_task = []
    bugs = []
    for result in state['results']:
        if result['status'] == "Failed":
            ids_failed_task.append(result["task_id"])
            continue

        bugs.extend(result["bugs"])
        num_success_task += 1

    if num_success_task > 0:
        status = "Partial Success"
    if num_success_task == 3:
        status = "Success"
        
    return {
        "judge_result": {
            "num_success_task": num_success_task,
            "ids_failed_task": ids_failed_task,
            "bugs": bugs,
            "status": status
        }
    }

graph = (
    StateGraph(State)
    .add_node("node_a", worker_a)
    .add_node("node_b", worker_b)
    .add_node("node_c", worker_c)
    .add_node("node_judge", judge)
    .add_edge(START, "node_a")
    .add_edge(START, "node_b")
    .add_edge(START, "node_c")
    .add_edge("node_a", "node_judge")
    .add_edge("node_b", "node_judge")
    .add_edge("node_c", "node_judge")
    .add_edge("node_judge", END)
    .compile()
)

result = graph.invoke({})
print(result)