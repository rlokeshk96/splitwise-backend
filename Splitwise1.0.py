from abc import ABC, abstractmethod
from enum import Enum
import uuid

class Splittype(Enum):
	EQUAL = "equal",
	EXACT = "exact",
	PERCENT = "percent"

class User:
	def __init__(self, name: str):
		self.name = name
		self.userid = str(uuid.uuid4())

class Expense:
	def __init__(self, paidby: str, amount: int, splitdetails: dict[str, int], splittype: SplitType):
		self.paidby = paidby
		self.amount = amount
		self.splitdetails = splitdetails
		self.splittype = splittype
		self.expenseid = str(uuid.uuid4())

class SplitStrategy(ABC):
	@abstractmethod
	def splitamount(self, expenseObj: Expense):
		pass

class EqualSplit(SplitStrategy):
	def splitamount(self, expenseObj: Expense) -> dict[str, float]:
		amount_in_paisa = expenseObj.amount*100
		len_of_ppl = len(expenseObj.splitdetails)
		calculated_shares = {}

		# Split amount/len(people) directly if there are no leftover amounts
		if amount_in_paisa%len_of_ppl == 0.0:
			equal_share = expenseObj.amount/float(len_of_ppl)
			for userid in expenseObj.splitdetails.keys():
				calculated_shares[userid] = equal_share

		# Split amount along with leftover share to solve Missing Penny problem
		else:
			base_share = amount_in_paisa//len_of_ppl
			leftover_share = amount_in_paisa%len_of_ppl

			shares_in_paisa = [base_share]*len_of_ppl

			for i in range(leftover_share):
				shares_in_paisa[i] += 1

			shares_in_rupees = [share/100 for share in shares_in_paisa]
			calculated_shares = dict(zip(expenseObj.splitdetails.keys(), shares_in_rupees))

		return calculated_shares

class ExactSplit(SplitStrategy):
	def splitamount(self, expenseObj: Expense) -> dict[str, float]:
		calculated_shares = {}
		# Assuming the exact amount for each user is split for the Expense amount and is verified by UI
		for userid, amount in expenseObj.splitdetails.items():
			if amount > 0:
				calculated_shares[userid] = round(float(amount),2)

		return calculated_shares

class PercentSplit(SplitStrategy):
	def splitamount(self, expenseObj: Expense) -> dict[str, float]:
		calculated_shares = {}
		# Assuming the sum of percentage for each user adds upto 100 and is verified by UI
		for userid, percent in expenseObj.splitdetails.items():
			calculated_shares[userid] = float(expenseObj.amount * percent//100)

		return calculated_shares

class Splitwise():
	def __init__(self):
		self.user_data : dict[str, User] = {}
		self.expense_data : dict[str, Expense] = {}
		self.user_balances: dict[str, dict[str,float]] = {}
		self.splitTypeStrategies = {
				Splittype.EQUAL: EqualSplit(),
				Splittype.EXACT: ExactSplit(),
				Splittype.PERCENT: PercentSplit()
		}
		self.net_balance_data : dict[str, list[float]] = {}

	def add_user(self, name: str) -> str:
		# check whether the user already exists
		for userid, userObj in self.user_data.items():
			if userObj.name == name:
				return userid

		user = User(name)
		self.user_data[user.userid] = user
		self.user_balances[user.userid] = {}
		return user.userid

	def add_expense(self, expenseObj: Expense):
		# Check whether the amount is less than 0
		if expenseObj.amount <= 0:
			raise ValueError("Amount should be greater than 0")

		# Check whether PaidBy/Creditor exists in user_data or not
		if expenseObj.paidby not in self.user_data.keys():
			raise ValueError(f"PaidBy {expenseObj.paidby} does not exist")

		# Check whether the Users from split-between exists in Userdata or not
		for userid in expenseObj.splitdetails.keys():
			if userid not in self.user_data.keys():
				raise ValueError(f"User {userid} does not exist")

		strategy = self.splitTypeStrategies.get(expenseObj.splittype)
		if not strategy:
			raise ValueError("Invalid Split Type")

		calculated_shares = strategy.splitamount(expenseObj)
		# Check the total sum of calculated shares equals to expense amount
		if sum(calculated_shares.values()) != expenseObj.amount:
			raise ValueError("Sum of Total shares among users doesn't add upto Expense amount")

		print(calculated_shares)
		creditor_uid = expenseObj.paidby
		for debtor_uid, share in calculated_shares.items():
				if debtor_uid != creditor_uid:
					self.update_userbalances(creditor_uid, debtor_uid, share)

	def update_userbalances(self, creditor_uid: str, debtor_uid: str, share: float):
		# Get the amount owed by Debitor to Creditor
		current_debt = self.user_balances[creditor_uid].get(debtor_uid,0.0)

		# Get the amount owed by Creditor to Debitor
		reverse_debt = self.user_balances[debtor_uid].get(creditor_uid, 0.0)

		print(f"Creditor :{self.user_data[creditor_uid].name} Debitor :{self.user_data[debtor_uid].name}")
		print(f"Reverse Debt :{reverse_debt:.2f}")
		print(f"Current Debt :{current_debt:.2f}")
		print(f"Share :{share:.2f}")
		if reverse_debt > 0:
			if reverse_debt < share:
				self.user_balances[debtor_uid][creditor_uid] = 0.0
				del self.user_balances[debtor_uid][creditor_uid]
				self.user_balances[creditor_uid][debtor_uid] = round(current_debt + (share - reverse_debt),2)
			else:
				self.user_balances[debtor_uid][creditor_uid] -= round(share,2)
		else:
			self.user_balances[creditor_uid][debtor_uid] = round(current_debt + share,2)

	def update_expense(self, expenseObj: Expense):

		return

	def settle_amount(self, paidby_uid: str, paidto_uid: str, amount: float):
		# Check whether both Paidby and PaidTo user exists:
		if paidby_uid not in self.user_data or paidto_uid not in self.user_data:
			raise ValueError("Either of the User doesn't exist")

		print(self.user_balances[paidto_uid].get(paidby_uid))
		outstanding_amount = self.user_balances[paidto_uid].get(paidby_uid)
		if not outstanding_amount:
			raise ValueError("User tries to settle amount for the expense which doesn't exists")

		# Check whether the amount settled is greater than Outstanding amount
		print(outstanding_amount)
		if outstanding_amount < amount:
			raise ValueError("Trying to settle more than the outstanding amount.")

		self.user_balances[paidto_uid][paidby_uid] -= round(amount,2)

	def show_balances(self, userid:str = None):
		if not userid:
			for creditor_uid, owing_data in self.user_balances.items():
				for debtor_uid, amount in owing_data.items():
					if amount > 0:
							print(f"{self.user_data[debtor_uid].name} -> {self.user_data[creditor_uid].name}: {amount:.2f}")

		else:
			for debtor_uid, amount in self.user_balances[userid].items():
				if amount > 0:
					print(f"{self.user_data[debtor_uid].name} owes {self.user_data[userid].name}: {amount:.2f}")
		
	def calculate_net_balances(self):
		for userid in self.user_data:
			# Get the receivables of current User
			receievable_amount = 0.0
			for debtor_uid, amount in self.user_balances[userid].items():
				if amount > 0:
					receievable_amount += self.user_balances[userid][debtor_uid]

			# Get the debts of current User
			total_debt_amount = 0.0
			for creditor_uid, owing_data in self.user_balances.items():
				if creditor_uid != userid:
					if not owing_data:
						continue
					each_debt_amount = self.user_balances[creditor_uid].get(userid, 0.0)
					if each_debt_amount > 0:
						total_debt_amount += each_debt_amount

			net_balance = receievable_amount - total_debt_amount

			self.net_balance_data[userid] = [total_debt_amount, receievable_amount, net_balance]		

	def show_net_balances(self):
		print("Name | Debt | Receievables | Balance")
		for userid, net_bal_list in self.net_balance_data.items():
			print(f"{self.user_data[userid].name} | {net_bal_list[0]:.2f} | {net_bal_list[1]:.2f} | {net_bal_list[2]:.2f}")

	def simplified_debts(self):
			# Get the maximum Debt and Maximum receivable from the net balances
			max_deb = min(v[-1] for v in self.net_balance_data.values())
			max_receievable = max(v[-1] for v in self.net_balance_data.values())

			# Create a map with users and their debts in ascending order
			debt_data = dict(
				sorted(
					((userid, value[-1]) for userid, value in self.net_balance_data.items() if value[-1] < 0),
					key=lambda x: x[1]
					))

			# Create a map with users and their receivables in descending order
			receivable_data = dict(
				sorted(
					((userid, value[-1]) for userid,value in self.net_balance_data.items() if value[-1] > 0),
					key=lambda x: x[1], reverse= True
					))
			# Get the Debts
			for debtor_uid, debt in debt_data.items():
				# Each Debtor pays his debt according to Creditor's receivables
				for creditor_uid, receivable in receivable_data.items():
					if receivable > 0:
						if debt + receivable <= 0:
							debt += receivable
							print(f"{self.user_data[debtor_uid].name} pays {self.user_data[creditor_uid].name} {receivable:.2f}")
							receivable_data[creditor_uid] = 0.0

						else:
							print(f"{self.user_data[debtor_uid].name} pays {self.user_data[creditor_uid].name} {abs(debt):.2f}")
							receivable_data[creditor_uid] += debt
							break
			return


if __name__ == "__main__":
	splitwise = Splitwise()

	user_data_cache: dict[str,str] = {}
	expense_data_cache: dict[str, Expense] = {}

	'''aliceid = splitwise.add_user("Alice")
	bobid = splitwise.add_user("Bob")
	charlieid = splitwise.add_user("Charlie")'''
	print("Please provide expense input as per below format or press 6")
	print("ADD_EXPENSE Alice 1200 4 Alice Bob Charlie David EQUAL")

	while True:
		choice = input("Enter you input: ")

		if choice == '1':
			sample_input = input()
			input_list = sample_input.split(" ")
			amount = int(input_list[2])
			splitdetails = {}
			num_of_ppl = int(input_list[3])
			splittype = input_list[4+ num_of_ppl]
			for i in range(num_of_ppl):
				userid = splitwise.add_user(input_list[4+i])
				user_data_cache[input_list[4+i]] = userid
				splitdetails[userid] = 0.0

				if input_list[4+ num_of_ppl] in ("EXACT","PERCENT"):
					splitdetails[userid] = int(input_list[5 + num_of_ppl + i])

			paidby_id = user_data_cache[input_list[1]]

			expenseObj = Expense(paidby_id, amount, splitdetails, Splittype[splittype])
			splitwise.add_expense(expenseObj)

		elif choice == '4':
			sample_input = input()
			input_list = sample_input.split(" ")
			paidbyid = user_data_cache[input_list[1]] 
			paidtoid = user_data_cache[input_list[2]]
			amount = float(input_list[3])
			splitwise.settle_amount(paidbyid,paidtoid,amount)

		elif choice == '5':
			splitwise.show_balances()
			userid = user_data_cache["Bob"]
			splitwise.show_balances(userid)
			splitwise.calculate_net_balances()
			splitwise.show_net_balances()
			splitwise.simplified_debts()

		elif choice == '6':
			break

	print("Showing all Balances: ")
	splitwise.show_all_balances()

	print("Showing Net Balances: ")
	splitwise.show_net_balances()

	






