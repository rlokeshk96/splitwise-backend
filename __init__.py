from orchestrator import SplitwiseService
from enums import GroupType, Category, SplitType
from schemas import Group, GroupMember, Expense, ExpenseSplit, Settlement, LedgerEntry, Balance
from helpers import User


if __name__ == "__main__":
	svc = SplitwiseService()

	# =========================================================================
	# 1. USER & GROUP MANAGEMENT
	# =========================================================================
	print("=== 1. User & Group Management ===")
	alice = svc.create_user("Alice", "alice@mail.com")
	bob = svc.create_user("Bob", "bob@mail.com")
	carol = svc.create_user("Carol", "carol@mail.com")
	outsider = svc.create_user("Mallory", "mallory@mail.com")

	trip = alice.create_group("Goa Trip")
	alice.add_member_to_group(trip.group_id, bob.user_id)
	alice.add_member_to_group(trip.group_id, carol.user_id)

	names = {
		alice.user_id: "Alice",
		bob.user_id: "Bob",
		carol.user_id: "Carol",
		outsider.user_id: "Mallory",
	}
	print("Goa Trip members:", [u.name for u in svc.get_users_in_group(trip.group_id)])

	# Guard check: duplicate member & non-member group expense
	try:
		alice.add_member_to_group(trip.group_id, bob.user_id)
	except ValueError as err:
		print("Correctly blocked duplicate member:", err)

	try:
		alice.add_expense(
			description="Unauthorized Hotel",
			amount=100,
			splittype=SplitType.EQUAL,
			split_details={alice.user_id: 0, outsider.user_id: 0},
			group_id=trip.group_id,
			category=Category.TRAVEL,
		)
	except ValueError as err:
		print("Correctly blocked non-member in group expense:", err)

	# =========================================================================
	# 2. ADDING EXPENSES (EQUAL, EXACT, PERCENT)
	# =========================================================================
	print("\n=== 2. Adding Expenses Across Split Types ===")
	# 2a. EQUAL split inside group (300 / 3 = 100 each)
	e_hotel = alice.add_expense(
		description="Hotel",
		amount=300.0,
		splittype=SplitType.EQUAL,
		split_details={alice.user_id: 0, bob.user_id: 0, carol.user_id: 0},
		group_id=trip.group_id,
		category=Category.LODGING,
	)

	# 2b. EXACT split outside group (Bob pays 150: Alice owes 50, Carol owes 100)
	e_dinner = bob.add_expense(
		description="Dinner",
		amount=150.0,
		splittype=SplitType.EXACT,
		split_details={alice.user_id: 50, carol.user_id: 100},
		category=Category.DINING,
	)

	# 2c. PERCENT split outside group (Carol pays 200: Alice 25% = 50, Bob 75% = 150)
	e_fuel = carol.add_expense(
		description="Fuel",
		amount=200.0,
		splittype=SplitType.PERCENT,
		split_details={alice.user_id: 25, bob.user_id: 75},
		category=Category.FUEL,
	)

	print("Alice overall balances:", {names[k]: v for k, v in alice.show_balances().items()})
	print("Alice Goa Trip balances:", {names[k]: v for k, v in alice.show_balances(group_id=trip.group_id).items()})
	print("Alice net balance (overall):", alice.show_net_balance())
	print("Alice net balance (Goa Trip):", alice.show_net_balance(group_id=trip.group_id))

	# =========================================================================
	# 3. UPDATING EXPENSES & ATOMIC ROLLBACK ON INVALID EDITS
	# =========================================================================
	print("\n=== 3. Updating Expenses & Atomic Validation ===")
	# 3a. Valid amount & split update (Hotel 300 -> 240, 80 each)
	alice.update_expense(
		e_hotel.expense_id,
		new_amount=240.0,
		new_split_details={alice.user_id: 0, bob.user_id: 0, carol.user_id: 0},
	)
	print("Alice Goa Trip balances after Hotel updated to 240:", {names[k]: v for k, v in alice.show_balances(group_id=trip.group_id).items()})

	# 3b. Metadata-only edit (version increments, ledger length unchanged)
	ledger_len_before = len(svc.ledger)
	alice.update_expense(e_hotel.expense_id, new_description="Hotel (Sea View)")
	print(
		f"Description updated to '{svc.expenses[e_hotel.expense_id].description}' | "
		f"Version: {svc.expenses[e_hotel.expense_id].version} | "
		f"Ledger unchanged: {len(svc.ledger) == ledger_len_before}"
	)

	# 3c. Rejected invalid split (must leave ledger, splits, and balances untouched)
	snap_before = (len(svc.ledger), len(svc.expensesplits), dict(svc.balances))
	try:
		alice.update_expense(
			e_hotel.expense_id,
			new_splittype=SplitType.EXACT,
			new_split_details={alice.user_id: 10, bob.user_id: 50},
		)
	except ValueError as err:
		print("Correctly rejected invalid split update:", err)
	snap_after = (len(svc.ledger), len(svc.expensesplits), dict(svc.balances))
	print("State identical after rejected update:", snap_before == snap_after)

	# 3d. Non-payer edit guard
	try:
		outsider.update_expense(e_hotel.expense_id, new_amount=999)
	except ValueError as err:
		print("Correctly blocked non-payer update:", err)

	# =========================================================================
	# 4. SETTLEMENTS & VALIDATION GUARDS
	# =========================================================================
	print("\n=== 4. Settlements & Validation Guards ===")
	# Guard checks: negative settlement & overpayment
	try:
		bob.settlement(alice.user_id, amount=-50, group_id=trip.group_id)
	except ValueError as err:
		print("Correctly rejected negative settlement:", err)

	try:
		bob.settlement(alice.user_id, amount=500, group_id=trip.group_id)
	except ValueError as err:
		print("Correctly rejected overpayment settlement:", err)

	# Valid settlement: Bob settles his 80 Goa Trip debt with Alice
	bob.settlement(alice.user_id, amount=80, group_id=trip.group_id)
	print("Alice Goa Trip balances after Bob settles 80:", {names[k]: v for k, v in alice.show_balances(group_id=trip.group_id).items()})

	# =========================================================================
	# 5. SOFT DELETION & REVERSAL
	# =========================================================================
	print("\n=== 5. Soft Deletion & Reversal ===")
	alice.delete_expense(e_hotel.expense_id)
	print(
		f"Hotel deleted_at set: {svc.expenses[e_hotel.expense_id].deleted_at is not None} | "
		f"Goa Trip balances after deletion: {alice.show_balances(group_id=trip.group_id)}"
	)
	try:
		alice.update_expense(e_hotel.expense_id, new_amount=100)
	except ValueError as err:
		print("Correctly blocked updating deleted expense:", err)

	# =========================================================================
	# 6. DEBT SIMPLIFICATION (4-PERSON GRAPH)
	# =========================================================================
	print("\n=== 6. Debt Simplification ===")
	svc_graph = SplitwiseService()
	a = svc_graph.create_user("A", "a@mail.com")
	b = svc_graph.create_user("B", "b@mail.com")
	c = svc_graph.create_user("C", "c@mail.com")
	d = svc_graph.create_user("D", "d@mail.com")

	a.add_expense(
		description="Dinner",
		amount=400,
		splittype=SplitType.EQUAL,
		split_details={a.user_id: 0, b.user_id: 0, c.user_id: 0, d.user_id: 0},
		category=Category.FOOD,
	)
	b.add_expense(
		description="Taxi",
		amount=120,
		splittype=SplitType.EQUAL,
		split_details={b.user_id: 0, c.user_id: 0},
		category=Category.DINING,
	)
	c.add_expense(
		description="Movie",
		amount=90,
		splittype=SplitType.EQUAL,
		split_details={c.user_id: 0, d.user_id: 0},
		category=Category.FUEL,
	)

	g_names = {a.user_id: "A", b.user_id: "B", c.user_id: "C", d.user_id: "D"}
	print("Raw pairwise balances:")
	for u in (a, b, c, d):
		print(f"  {g_names[u.user_id]}: {{{', '.join(f'{g_names[k]}: {v}' for k, v in u.show_balances().items())}}}")

	net = svc_graph.get_net_balances()
	print("Net balance per person:", {g_names[k]: v for k, v in net.items()})

	txns = svc_graph.show_simplified_debts()
	print("Simplified transactions (payer -> payee):")
	for payer, payee, amt in txns:
		print(f"  {g_names[payer]} pays {g_names[payee]}: {amt}")