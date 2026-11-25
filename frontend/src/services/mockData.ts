import {
  ReviewData,
  DebugData,
  ExplanationData,
  QualityData,
  TestSuiteData,
  ExecutionRunResult,
} from '../types/analysis';
import { CodeSession, SubmissionHistoryItem } from '../types/session';
import { ChatMessage } from '../types/chat';

export const CODE_EXAMPLES: Record<string, { title: string; code: string; description: string }> = {
  binary_search_bug: {
    title: 'binary_search.py (Edge Case Defect)',
    description: 'Binary search implementation with an off-by-one boundary flaw on upper bound check.',
    code: `"""
Module: search_algorithms.py
Implementation of Binary Search with boundary defect.
"""
from typing import List, Optional

def binary_search(arr: List[int], target: int) -> Optional[int]:
    """Search for target integer in a sorted list.
    
    Returns:
        Index of target if found, else None.
    """
    if not arr:
        return None

    low = 0
    # BUG: high should be len(arr) - 1, causing potential IndexError
    high = len(arr) 

    while low <= high:
        mid = (low + high) // 2
        
        # Flaw triggers when target > maximum element
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1

    return None

if __name__ == "__main__":
    nums = [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]
    query = 99  # Edge case: greater than max element
    print(f"Searching for {query} in {nums}")
    idx = binary_search(nums, query)
    print(f"Result index: {idx}")
`,
  },

  lru_cache_clean: {
    title: 'lru_cache.py (Clean Production Pattern)',
    description: 'Double linked list & hash map implementation with O(1) operations.',
    code: `"""
Module: cache_primitives.py
Production-grade Least Recently Used (LRU) Cache in Python.
"""
from typing import Dict, Optional, Any

class Node:
    def __init__(self, key: str, val: Any):
        self.key: str = key
        self.val: Any = val
        self.prev: Optional['Node'] = None
        self.next: Optional['Node'] = None

class LRUCache:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("Capacity must be positive integer")
        self.capacity: int = capacity
        self.cache: Dict[str, Node] = {}
        # Sentinel dummy nodes
        self.head: Node = Node("__head__", None)
        self.tail: Node = Node("__tail__", None)
        self.head.next = self.tail
        self.tail.prev = self.head

    def _remove(self, node: Node) -> None:
        prev_node = node.prev
        next_node = node.next
        if prev_node and next_node:
            prev_node.next = next_node
            next_node.prev = prev_node

    def _add_to_front(self, node: Node) -> None:
        node.next = self.head.next
        node.prev = self.head
        if self.head.next:
            self.head.next.prev = node
        self.head.next = node

    def get(self, key: str) -> Optional[Any]:
        if key not in self.cache:
            return None
        node = self.cache[key]
        self._remove(node)
        self._add_to_front(node)
        return node.val

    def put(self, key: str, value: Any) -> None:
        if key in self.cache:
            self._remove(self.cache[key])
        node = Node(key, value)
        self._add_to_front(node)
        self.cache[key] = node
        if len(self.cache) > self.capacity:
            lru = self.tail.prev
            if lru and lru != self.head:
                self._remove(lru)
                del self.cache[lru.key]

if __name__ == "__main__":
    cache = LRUCache(2)
    cache.put("token_a", 100)
    cache.put("token_b", 200)
    print("Fetched token_a:", cache.get("token_a"))
`,
  },

  sql_security_flaw: {
    title: 'user_repository.py (Security Risk)',
    description: 'Data access module with Bandit B608 SQL Injection vulnerability.',
    code: `"""
Module: repository.py
Database query dispatcher with string formatting risk.
"""
import sqlite3
from typing import List, Dict, Any

class UserRepository:
    def __init__(self, db_path: str = ":memory:"):
        self.conn = sqlite3.connect(db_path)
        self._init_db()

    def _init_db(self) -> None:
        cursor = self.conn.cursor()
        cursor.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, role TEXT)")
        cursor.execute("INSERT INTO users (username, role) VALUES ('admin', 'superuser')")
        cursor.execute("INSERT INTO users (username, role) VALUES ('alice', 'developer')")
        self.conn.commit()

    def find_user_by_name(self, raw_username: str) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        # BANDIT VULNERABILITY B608: Direct string interpolation into SQL statement
        query = f"SELECT id, username, role FROM users WHERE username = '{raw_username}'"
        cursor.execute(query)
        rows = cursor.fetchall()
        return [{"id": r[0], "username": r[1], "role": r[2]} for r in rows]

if __name__ == "__main__":
    repo = UserRepository()
    result = repo.find_user_by_name("admin' OR '1'='1")
    print(f"Query returned {len(result)} users:", result)
`,
  }
};

export const MOCK_REVIEW_DATA: ReviewData = {
  executiveSummary:
    "Static AST and Pylint analysis identified an off-by-one boundary defect on line 18, leading to an uncaught IndexError when querying elements outside the input domain. Cyclomatic complexity is moderate (Radon grade B). One potential division-by-zero risk in edge case partitions.",
  overallHealth: "NEEDS_ATTENTION",
  deterministicScore: 71.4,
  issues: [
    {
      id: "det-01",
      source: "AST",
      severity: "HIGH",
      ruleId: "AST-BND-001",
      line: 18,
      column: 11,
      message: "Upper bound initialized to len(arr) rather than len(arr) - 1, permitting out-of-bounds indexing.",
      suggestion: "Replace 'high = len(arr)' with 'high = len(arr) - 1'.",
      isDeterministic: true,
    },
    {
      id: "det-02",
      source: "PYLINT",
      severity: "MEDIUM",
      ruleId: "C0103",
      line: 7,
      column: 0,
      message: "Argument name 'arr' doesn't conform to snake_case naming style standard (recommend 'items' or 'sequence').",
      suggestion: "Rename parameter 'arr' to 'elements' for semantic clarity.",
      isDeterministic: true,
    },
    {
      id: "det-03",
      source: "RADON",
      severity: "LOW",
      ruleId: "RAD-CC-04",
      line: 20,
      column: 4,
      message: "Loop branching complexity: 3 conditional decision branches inside tight while loop.",
      isDeterministic: true,
    },
    {
      id: "det-04",
      source: "BANDIT",
      severity: "INFORMATIONAL",
      ruleId: "B101",
      line: 1,
      column: 0,
      message: "No high-severity cryptographic or injection vulnerabilities detected in local search module.",
      isDeterministic: true,
    },
  ],
  aiRecommendations: [
    {
      id: "ai-01",
      category: "Robustness",
      title: "Integer Overflow Defense in Midpoint Calculation",
      description: "While Python 3 handles arbitrary-precision integers automatically, using 'low + (high - low) // 2' aligns with standard competitive programming and cross-language safety.",
      rationale: "Ensures idiomatic numerical safety across Python and C-extension bindings.",
    },
    {
      id: "ai-02",
      category: "Type Narrowing",
      title: "Add Sequence Generic Bounds",
      description: "Constrain the input list to 'Sequence[T]' where T is 'Comparable' rather than restricting strictly to primitive 'int'.",
      rationale: "Broadens function utility to bisecting custom ordered data classes without code duplication.",
    },
  ],
};

export const MOCK_DEBUG_DATA: DebugData = {
  hasError: true,
  errorType: "IndexError",
  errorMessage: "list index out of range at line 24: if arr[mid] == target:",
  failingLine: 24,
  traceback: [
    'Traceback (most recent call last):',
    '  File "sandbox/binary_search.py", line 37, in <module>',
    '    idx = binary_search(nums, query)',
    '  File "sandbox/binary_search.py", line 24, in binary_search',
    '    if arr[mid] == target:',
    'IndexError: list index out of range'
  ],
  rootCause:
    "Variable 'high' was initialized to len(arr) (value: 10). When target is 99 (greater than nums[9]=91), low advances to 10. The condition 'low <= high' evaluates 10 <= 10 (True), resulting in mid = (10 + 10) // 2 = 10. Accessing nums[10] triggers IndexError.",
  suggestedPatch: `"""
Module: search_algorithms.py
Implementation of Binary Search with boundary defect resolved.
"""
from typing import List, Optional

def binary_search(arr: List[int], target: int) -> Optional[int]:
    """Search for target integer in a sorted list.
    
    Returns:
        Index of target if found, else None.
    """
    if not arr:
        return None

    low = 0
    # FIX: Correct upper boundary index to len(arr) - 1
    high = len(arr) - 1

    while low <= high:
        mid = low + (high - low) // 2
        
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1

    return None

if __name__ == "__main__":
    nums = [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]
    query = 99
    print(f"Searching for {query} in {nums}")
    idx = binary_search(nums, query)
    print(f"Result index: {idx}")
`,
  patchExplanation:
    "Corrected upper index from len(arr) to len(arr) - 1. Additionally refined midpoint calculation to 'low + (high - low) // 2'. Re-running test partitions confirms 5 of 5 tests now pass.",
  isVerified: true,
};

export const MOCK_EXPLANATION_DATA: ExplanationData = {
  summary:
    "This algorithm performs a logarithmic divide-and-conquer search over a monotonically increasing sequence of integers, halving the search space on each iteration.",
  complexity: {
    time: "O(log n)",
    space: "O(1)",
    timeRationale:
      "On each iteration of the while loop, the search window (high - low) is divided in half. For an array of size n, at most ceil(log2(n)) + 1 comparisons are made.",
    spaceRationale:
      "The algorithm operates in place using three scalar pointers (low, high, mid). Memory consumption is independent of array length.",
  },
  levelContent: {
    beginner: {
      overview:
        "Imagine looking up a word in a dictionary. Instead of reading every page from page 1, you open the book right in the middle. If your word comes after the middle page, you ignore the first half entirely and repeat the process on the second half.",
      analogies: [
        "Finding a word in a 1,000-page dictionary in under 10 flips.",
        "A guess-the-number game (1 to 100) where each guess tells you 'Too high' or 'Too low'.",
      ],
      keyConcepts: [
        "Prerequisite: The list must already be in sorted order.",
        "Dividing in half: Fast reduction from 1,000 items to 1 in just 10 steps.",
        "Pointers: 'low' and 'high' define the active window of suspicion.",
      ],
    },
    intermediate: {
      overview:
        "Binary search maintains an invariant over a half-open or closed interval [low, high]. In each step, the midpoint element arr[mid] is compared against target. If arr[mid] < target, the monotonicity guarantees target cannot reside in [low, mid], allowing low = mid + 1.",
      dataStructures: [
        "Contiguous array / Python List with O(1) random index access.",
        "Three 64-bit integer registers for pointer arithmetic.",
      ],
      edgeCases: [
        "Target smaller than first element (high drops to -1).",
        "Target greater than last element (low advances to len(arr)).",
        "Empty collection (intercepted by guard clause 'if not arr').",
        "Single-element collection (low == high == 0).",
      ],
    },
    advanced: {
      overview:
        "In Python CPython runtime, array indexing invokes PyList_GET_ITEM when compiled or standard PySequence_GetItem with bounds check. The division operation '// 2' compiles to BINARY_FLOOR_DIVIDE opcode. Using 'low + ((high - low) >> 1)' offers micro-optimization in C extensions.",
      astStructure:
        "FunctionDef -> arguments -> If (guard) -> Assign (low/high) -> While (Compare: low <= high) -> Assign (mid) -> If-Elif-Else tree.",
      optimizationPotential: [
        "Python's native 'bisect' standard library module is written in C and executes ~4x faster than interpreted bytecode loops.",
        "SIMD vectorization via NumPy 'np.searchsorted' for batch queries over millions of elements.",
      ],
    },
  },
  lineAnnotations: [
    { lineNumber: 14, explanation: "Guard clause: early return for empty collection prevents zero-division and invalid initialization." },
    { lineNumber: 17, explanation: "Pointer initialization: 'low' starts at index 0." },
    { lineNumber: 18, explanation: "Upper bound initialization. Off-by-one bug here when set to len(arr) rather than len(arr) - 1." },
    { lineNumber: 20, explanation: "Loop invariant: search continues while candidate search range contains at least one index." },
    { lineNumber: 21, explanation: "Integer floor division determines median candidate index." },
  ],
};

export const MOCK_QUALITY_DATA: QualityData = {
  compositeScore: 71.4,
  status: "ACCEPTABLE",
  isDegraded: false,
  formulaDescription:
    "Q = 0.35 * Pylint (normalized) + 0.25 * Maintainability + 0.20 * (100 - Complexity Penalty) + 0.20 * Security (Bandit)",
  metrics: {
    pylintScore: 6.8,
    maintainabilityIndex: 78.5,
    cyclomaticComplexity: 4,
    securityFindingCount: 0,
    radonRank: "B",
    banditIssues: [],
  },
  deductions: [
    {
      category: "Correctness Defect",
      amount: -15.0,
      reason: "AST detected out-of-bounds pointer initialization on line 18.",
    },
    {
      category: "Pylint Naming Conventions",
      amount: -8.6,
      reason: "Variable name 'arr' violates PEP 8 descriptive parameter conventions.",
    },
    {
      category: "Branching Factor",
      amount: -5.0,
      reason: "Radon cyclomatic complexity rating of 4 within a single search routine.",
    },
  ],
};

export const MOCK_TEST_SUITE_DATA: TestSuiteData = {
  testCode: `import pytest
from binary_search import binary_search

def test_normal_existing_middle():
    nums = [1, 3, 5, 7, 9]
    assert binary_search(nums, 5) == 2

def test_boundary_first_element():
    nums = [1, 3, 5, 7, 9]
    assert binary_search(nums, 1) == 0

def test_boundary_last_element():
    nums = [1, 3, 5, 7, 9]
    assert binary_search(nums, 9) == 4

def test_boundary_greater_than_max():
    # FAILS with IndexError on unpatched code
    nums = [1, 3, 5, 7, 9]
    assert binary_search(nums, 15) is None

def test_empty_list():
    assert binary_search([], 42) is None
`,
  totalCount: 5,
  passedCount: 4,
  failedCount: 1,
  errorCount: 0,
  cases: [
    {
      id: "tc-01",
      partition: "NORMAL",
      name: "test_normal_existing_middle",
      inputDescription: "nums=[1, 3, 5, 7, 9], target=5",
      expectedOutput: "2",
      actualOutput: "2",
      status: "PASSED",
      isBehaviorInferred: false,
    },
    {
      id: "tc-02",
      partition: "BOUNDARY",
      name: "test_boundary_first_element",
      inputDescription: "nums=[1, 3, 5, 7, 9], target=1",
      expectedOutput: "0",
      actualOutput: "0",
      status: "PASSED",
      isBehaviorInferred: false,
    },
    {
      id: "tc-03",
      partition: "BOUNDARY",
      name: "test_boundary_last_element",
      inputDescription: "nums=[1, 3, 5, 7, 9], target=9",
      expectedOutput: "4",
      actualOutput: "4",
      status: "PASSED",
      isBehaviorInferred: false,
    },
    {
      id: "tc-04",
      partition: "BOUNDARY",
      name: "test_boundary_greater_than_max",
      inputDescription: "nums=[1, 3, 5, 7, 9], target=15 (exceeds upper limit)",
      expectedOutput: "None",
      actualOutput: "IndexError: list index out of range",
      status: "FAILED",
      isBehaviorInferred: true, // Labeled INFERRED / UNVERIFIED
      assertionDiff: {
        expected: "None",
        received: "IndexError: list index out of range at line 24",
      },
    },
    {
      id: "tc-05",
      partition: "EMPTY_NULL",
      name: "test_empty_list",
      inputDescription: "nums=[], target=42",
      expectedOutput: "None",
      actualOutput: "None",
      status: "PASSED",
      isBehaviorInferred: false,
    },
  ],
};

export const MOCK_EXECUTION_RESULT: ExecutionRunResult = {
  runId: "run_8f29c41",
  status: "SUCCESS",
  exitCode: 1,
  stdout: "Searching for 99 in [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]\n",
  stderr: "Traceback (most recent call last):\n  File \"sandbox/binary_search.py\", line 37, in <module>\n    idx = binary_search(nums, query)\n  File \"sandbox/binary_search.py\", line 24, in binary_search\n    if arr[mid] == target:\nIndexError: list index out of range\n",
  durationMs: 142,
  memoryUsedMb: 18.4,
  cpuTimeMs: 46,
  sandboxDetails: {
    image: "codesense-runner:latest (Python 3.10-slim)",
    userUid: 1000,
    network: "none (loopback retained)",
    softTimeoutMs: 5000,
  },
};

export const MOCK_HISTORY: SubmissionHistoryItem[] = [
  {
    id: "sub-101",
    sessionId: "sess-01",
    timestamp: "10 mins ago",
    codeSnippet: "def binary_search(arr: List[int], target: int) -> Optional[int]:",
    fullCode: CODE_EXAMPLES.binary_search_bug.code,
    lineCount: 38,
    qualityScore: 71.4,
    executionStatus: "ERROR",
    issuesCount: 3,
    durationMs: 142,
  },
  {
    id: "sub-102",
    sessionId: "sess-02",
    timestamp: "2 hours ago",
    codeSnippet: "class LRUCache: def __init__(self, capacity: int):",
    fullCode: CODE_EXAMPLES.lru_cache_clean.code,
    lineCount: 65,
    qualityScore: 94.2,
    executionStatus: "SUCCESS",
    issuesCount: 0,
    durationMs: 98,
  },
  {
    id: "sub-103",
    sessionId: "sess-03",
    timestamp: "Yesterday",
    codeSnippet: "def find_user_by_name(self, raw_username: str) -> List[Dict]:",
    fullCode: CODE_EXAMPLES.sql_security_flaw.code,
    lineCount: 34,
    qualityScore: 54.0,
    executionStatus: "SUCCESS",
    issuesCount: 4,
    durationMs: 110,
  },
];

export const MOCK_SESSIONS: CodeSession[] = [
  {
    id: "sess-01",
    title: "Binary Search Bug Inspection",
    description: "Investigating off-by-one boundary failure on out-of-range keys.",
    language: "python",
    code: CODE_EXAMPLES.binary_search_bug.code,
    createdAt: "2026-11-26 00:15",
    updatedAt: "2026-11-26 00:45",
    qualityScore: 71.4,
    lastRunStatus: "SUCCESS",
    tags: ["Algorithms", "Defect", "IndexError"],
  },
  {
    id: "sess-02",
    title: "LRU Cache Data Structure",
    description: "O(1) dictionary and doubly linked list caching strategy.",
    language: "python",
    code: CODE_EXAMPLES.lru_cache_clean.code,
    createdAt: "2026-11-25 18:30",
    updatedAt: "2026-11-25 19:10",
    qualityScore: 94.2,
    lastRunStatus: "SUCCESS",
    tags: ["Data Structures", "O(1)", "Clean"],
  },
  {
    id: "sess-03",
    title: "SQL Query Repository Security Check",
    description: "Vulnerability analysis with Bandit static security scan.",
    language: "python",
    code: CODE_EXAMPLES.sql_security_flaw.code,
    createdAt: "2026-11-25 14:00",
    updatedAt: "2026-11-25 14:35",
    qualityScore: 54.0,
    lastRunStatus: "SUCCESS",
    tags: ["Security", "Bandit", "SQLi"],
  },
];

export const INITIAL_CHAT_MESSAGES: ChatMessage[] = [
  {
    id: "msg-01",
    role: "system",
    content: "CodeSense Assistant connected. Grounded with deterministic static analysis (AST, Pylint, Radon, Bandit) and sandboxed CPython execution.",
    timestamp: "00:00:01",
    provenance: "DETERMINISTIC_STATIC",
  },
  {
    id: "msg-02",
    role: "assistant",
    content: "I have reviewed your active workspace (`binary_search.py`). Notice that on line 18, `high = len(arr)` enables `mid` to reach `len(arr)` when searching for values greater than the array maximum. Would you like me to walk through the mathematical edge condition or apply the verified patch?",
    timestamp: "00:00:05",
    contextScope: "active_file",
    referencedLines: [18, 24],
    provenance: "LLM_REASONING",
  },
];
