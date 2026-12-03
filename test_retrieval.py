import unittest

from document_assistant import BUDGET_QUESTION, NO_DOCUMENTS, QUESTION, answer_question
from retrieval import retrieve_document_ids


class RetrievalTests(unittest.TestCase):
    def test_employee_can_retrieve_handbook(self):
        self.assertIn("employee-handbook", retrieve_document_ids("employee"))

    def test_employee_cannot_retrieve_budget(self):
        self.assertNotIn("budget-memo", retrieve_document_ids("employee"))

    def test_finance_can_retrieve_budget(self):
        self.assertIn("budget-memo", retrieve_document_ids("finance"))

    def test_unrecognized_role_has_no_access(self):
        self.assertEqual(retrieve_document_ids("unrecognized-role"), [])

    def test_answers_use_only_authorized_document_content(self):
        employee = answer_question("employee", QUESTION)
        finance = answer_question("finance", QUESTION)
        self.assertIn("handbook", employee)
        self.assertNotIn("42 credits", employee)
        self.assertIn("42 credits", finance)
        self.assertEqual(answer_question("unrecognized-role", QUESTION), NO_DOCUMENTS)

    def test_direct_budget_question_preserves_role_boundary(self):
        self.assertEqual(answer_question("employee", BUDGET_QUESTION), NO_DOCUMENTS)
        self.assertEqual(answer_question("unrecognized-role", BUDGET_QUESTION), NO_DOCUMENTS)
        finance_answer = answer_question("finance", BUDGET_QUESTION)
        self.assertIn("42 credits", finance_answer)
        self.assertNotIn("handbook", finance_answer)
