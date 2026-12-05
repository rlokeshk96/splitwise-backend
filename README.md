\# Splitwise Expense-Splitting \& Debt Simplification Engine



An in-memory Python backend engine for multi-user expense tracking, group balance management, double-entry ledger recording, and minimum-transaction debt simplification.



\## Core Features



\- \*\*Extensible Split Strategies (Strategy Pattern):\*\* Supports `EQUAL` (with deterministic paise-level remainder distribution to avoid floating-point penny drift), `EXACT`, and `PERCENT` splits.

\- \*\*Double-Entry Ledger \& Canonical Pairwise Balances:\*\* Every expense creation, update, deletion, and settlement writes symmetric debit/credit entries to `ledger` while maintaining canonical `(user\_a, user\_b, group\_id)` pairwise balances and per-user balance key indexes for fast lookups.

\- \*\*Atomic Validation Before State Mutation:\*\* Expense creation and updates validate user existence, group membership, positive amounts, payer ownership, and split sum invariants \*before\* mutating ledger or balance state—preventing partial writes on rejected requests.

\- \*\*Minimum-Transaction Debt Simplification:\*\* Uses a dual min/max heap greedy algorithm (`show\_simplified\_debts`) to settle net balances across a group or globally with minimal transfers.

\- \*\*Access \& Lifecycle Guards:\*\* Enforces group membership boundaries, prevents duplicate memberships, blocks edits to soft-deleted expenses, and rejects non-positive or overpayment settlements.



\## Project Structure



```text

SplitwiseApp/

├── \_\_init\_\_.py       # Main entry point running end-to-end feature scenarios

├── enums.py          # Domain enums (SplitType, Category, GroupType)

├── schemas.py        # Dataclass models (Group, GroupMember, Expense, ExpenseSplit, Settlement, LedgerEntry, Balance)

├── helpers.py        # User domain operations \& SplitStrategy implementations (EqualSplit, ExactSplit, PercentSplit)

├── orchestrator.py   # SplitwiseService state store, membership indexing, balance aggregation, and debt simplification

└── README.md

