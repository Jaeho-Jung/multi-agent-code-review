import operator

from typing_extensions import TypedDict
from typing import Annotated

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

'''
- Task	작업 ID, 분석 대상 파일, 작업 설명 저장
- State	사용자 요청, 파일, 전체 작업 목록, Worker 결과, Judge 결과 관리
- WorkerState	개별 Worker에 할당된 작업과 필요한 소스 코드 저장
- planner()	파일 하나당 하나의 Task 생성, 고유한 ID 부여
- dispatch()	Send를 이용하여 Task마다 Worker 실행 요청
- worker()	할당된 작업 수행, 성공 또는 실패 결과 반환
- judge()	전체 작업 결과 통합 및 분석 상태 판단
'''

class Bug(TypedDict):
    bug: str

class Task(TypedDict):
    task_id: str
    filename: str
    description: str

class WorkerState(TypedDict):
    task: Task
    source_code: str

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

class State(TypedDict):
    request: str
    files: dict[str, str]
    tasks: list[Task]
    results: Annotated[list[WorkerResult], operator.add]
    judge_result: JudgeResult


def planner(state: State):
    _id = ord("A")
    tasks = []
    for filename in state["files"]:
        tasks.append({
            "task_id": chr(_id),
            "filename": filename,
            "description": "Detect bugs in " + filename
        })
        _id += 1
    return {
        "tasks": tasks
    }

def dispatch(state: State):
    print(state["tasks"])
    return [
        Send("worker_node", {
            "task": task,
            "source_code": state["files"][task["filename"]]
        })
        for task in state["tasks"]
    ]

def worker(worker_state:WorkerState):
    task = worker_state["task"]
    # raise TimeoutError()
    bugs = []
    errors = []
    status = "Failed"

    try:
        if task["filename"] == "cart.py":
            bugs = [{"bug": "bug_1"}]
            status = "Success"
        elif task["filename"] == "payment.py":
            raise TimeoutError
        else:
            status = "Success"

        return {
            "results": [{
                "task_id": task["task_id"],
                "status": status,
                "bugs": bugs,
                "errors": errors
            }]
        }
    except TimeoutError:
        errors = ["TimeoutError"]
        return {
            "results": [{
                "task_id": task["task_id"],
                "status": status,
                "bugs": bugs,
                "errors": errors
            }]
        }

def judge(state: State):
    ids_failed_task = []
    num_success_task = 0
    bugs = []
    status = "Failed"

    for result in state["results"]:
        if result["status"] == "Failed":
            ids_failed_task.append(result["task_id"])
            continue

        bugs.extend(result["bugs"])
        num_success_task += 1

    if num_success_task > 0:
        status = "Partial Success"
    if num_success_task == len(state["tasks"]):
        status = "Success"
        
    return {
        "judge_result": {
            "num_success_task": num_success_task,
            "ids_failed_task": ids_failed_task,
            "bugs": bugs,
            "status": status
        }
    }


# planner -> dispatch에는 conditional edge 사용!
graph = (
    StateGraph(State)
    .add_node("planner_node", planner)
    .add_node("worker_node", worker)
    .add_node("judge_node", judge)
    .add_edge(START, "planner_node")
    .add_conditional_edges("planner_node", dispatch)
    .add_edge("worker_node", "judge_node")
    .add_edge("judge_node", END)
    .compile()
)

# -------------------- Test --------------------

from collections import Counter

# (files, success_count, failed_count, bug_count, status)
test_cases = [
    (["cart.py"], 1, 0, 1, "Success"),
    (["cart.py", "discount.py"], 2, 0, 1, "Success"),
    (["cart.py", "discount.py", "payment.py"], 2, 1, 1, "Partial Success"),
    (["payment.py"], 0, 1, 0, "Failed"),
]

for files, success, failed, bugs, status in test_cases:
    result = graph.invoke({
        "request": "Detect bugs in the codebase.",
        "files": {filename: "..." for filename in files}
    })

    judge = result["judge_result"]

    assert len(result["tasks"]) == len(files)
    assert Counter(t["task_id"] for t in result["tasks"]) == \
           Counter(r["task_id"] for r in result["results"])

    assert judge["num_success_task"] == success
    assert len(judge["ids_failed_task"]) == failed
    assert len(judge["bugs"]) == bugs
    assert judge["status"] == status

    print(f"PASS: {files}")