"""
Tools for the Financial Detective Agent (Fixed Sandbox)
"""
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from pathlib import Path
import uuid


class FinancialTools:
    def __init__(self, data_dir: str = "./data", sandbox_dir: str = "./data/sandbox"):
        self.data_dir = Path(data_dir)
        self.sandbox_dir = Path(sandbox_dir)
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)

        print(f"[DEBUG] FinancialTools initialized")
        print(f"[DEBUG] Data dir: {self.data_dir}")
        print(f"[DEBUG] Sandbox dir: {self.sandbox_dir}")

        # Load data files
        self.billing_plans = self._load_json("billing_plans.json")
        self.invoices = self._load_json("invoices.json")
        self.credit_memos = self._load_json("credit_memos.json")
        self.exchange_rates = self._load_json("exchange_rates.json")

        print(f"[DEBUG] Loaded {len(self.billing_plans)} billing plans")
        print(f"[DEBUG] Loaded {len(self.invoices)} invoices")

        # Initialize sandbox files if they don't exist
        self._init_sandbox()

    def _load_json(self, filename: str) -> Any:
        """Load JSON file from data or sandbox directory"""
        # Check if it's a sandbox file
        if filename in ["make_good_invoices.json", "credit_memos_applied.json",
                       "plan_amendments.json", "audit_log.json"]:
            filepath = self.sandbox_dir / filename
        else:
            filepath = self.data_dir / filename

        if filepath.exists():
            try:
                with open(filepath, "r") as f:
                    data = json.load(f)
                    return data if data is not None else []
            except Exception as e:
                print(f"[ERROR] Failed to load {filepath}: {e}")
                return []

        print(f"[DEBUG] File {filepath} does not exist, returning empty list")
        return []

    def _save_json(self, filename: str, data: Any, sandbox: bool = False):
        """Save JSON file"""
        if sandbox:
            filepath = self.sandbox_dir / filename
        else:
            filepath = self.data_dir / filename

        try:
            # Ensure directory exists
            filepath.parent.mkdir(parents=True, exist_ok=True)

            with open(filepath, 'w') as f:
                json.dump(data, f, indent=2)

            print(f"[DEBUG] Saved {len(data) if isinstance(data, list) else 1} items to {filepath}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to save to {filepath}: {e}")
            return False

    def _init_sandbox(self):
        """Initialize sandbox files"""
        sandbox_files = {
            "make_good_invoices.json": [],
            "credit_memos_applied.json": [],
            "plan_amendments.json": [],
            "audit_log.json": []
        }

        for filename, default_data in sandbox_files.items():
            filepath = self.sandbox_dir / filename
            if not filepath.exists():
                print(f"[DEBUG] Creating sandbox file: {filename}")
                self._save_json(filename, default_data, sandbox=True)
            else:
                print(f"[DEBUG] Sandbox file exists: {filename}")

    def load_plan(self, plan_id: str) -> Dict[str, Any]:
        """Load billing plan details by plan_id"""
        print(f"[DEBUG] Loading plan: {plan_id}")

        for plan in self.billing_plans:
            if plan.get("plan_id") == plan_id:
                print(f"[DEBUG] Found plan: {plan_id}")
                return {
                    "success": True,
                    "plan": plan
                }

        print(f"[DEBUG] Plan not found: {plan_id}")
        return {
            "success": False,
            "error": f"Plan {plan_id} not found"
        }

    def query_invoices(self,
                      plan_id: Optional[str] = None,
                      customer_name: Optional[str] = None,
                      start_date: Optional[str] = None,
                      end_date: Optional[str] = None,
                      status: Optional[str] = None) -> Dict[str, Any]:
        """Query invoices with filters"""
        print(f"[DEBUG] Querying invoices with filters: plan_id={plan_id}, customer={customer_name}")

        filtered_invoices = self.invoices.copy()

        if plan_id:
            filtered_invoices = [inv for inv in filtered_invoices if inv.get("plan_id") == plan_id]

        if customer_name:
            filtered_invoices = [inv for inv in filtered_invoices if inv.get("customer_name") == customer_name]

        if start_date:
            filtered_invoices = [inv for inv in filtered_invoices if inv.get("issue_date", "") >= start_date]

        if end_date:
            filtered_invoices = [inv for inv in filtered_invoices if inv.get("issue_date", "") <= end_date]

        if status:
            filtered_invoices = [inv for inv in filtered_invoices if inv.get("status") == status]

        print(f"[DEBUG] Found {len(filtered_invoices)} invoices")

        return {
            "success": True,
            "invoices": filtered_invoices,
            "count": len(filtered_invoices)
        }

    def fx_convert(self,
                   amount: float,
                   from_currency: str,
                   to_currency: str,
                   on_date: Optional[str] = None) -> Dict[str, Any]:
        """Convert currency using exchange rates"""
        if from_currency == to_currency:
            return {
                "success": True,
                "original_amount": amount,
                "converted_amount": amount,
                "from_currency": from_currency,
                "to_currency": to_currency,
                "rate": 1.0
            }

        # Find exchange rate
        rate = None
        for er in self.exchange_rates:
            if (er.get("from_currency") == from_currency and
                er.get("to_currency") == to_currency):
                if on_date is None or er.get("date") == on_date:
                    rate = er.get("rate")
                    break

        if rate is None:
            return {
                "success": False,
                "error": f"No exchange rate found for {from_currency} to {to_currency}"
            }

        converted_amount = amount * rate

        return {
            "success": True,
            "original_amount": amount,
            "converted_amount": round(converted_amount, 2),
            "from_currency": from_currency,
            "to_currency": to_currency,
            "rate": rate,
            "date": on_date
        }

    def propose_make_good_invoice(self,
                                  plan_id: str,
                                  amount: float,
                                  reason: str,
                                  currency: Optional[str] = None) -> Dict[str, Any]:
        """Propose a make-good invoice for missing revenue"""
        print(f"[DEBUG] Proposing make-good invoice for plan {plan_id}, amount {amount}")

        # Get plan details to validate
        plan_result = self.load_plan(plan_id)
        if not plan_result.get("success"):
            return plan_result

        plan = plan_result["plan"]
        invoice_currency = currency or plan.get("currency", "USD")

        proposal_id = f"PROP-MG-{uuid.uuid4().hex[:8].upper()}"

        proposal = {
            "action_id": proposal_id,
            "action_type": "make_good_invoice",
            "plan_id": plan_id,
            "customer_name": plan.get("customer_name"),
            "details": {
                "amount": amount,
                "currency": invoice_currency,
                "reason": reason
            },
            "reason": reason,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }

        print(f"[DEBUG] Created proposal: {proposal_id}")

        return {
            "success": True,
            "proposal": proposal,
            "message": f"Make-good invoice proposal created for {amount} {invoice_currency}"
        }

    def propose_credit_memo(self,
                           invoice_id: str,
                           amount: float,
                           reason: str,
                           currency: Optional[str] = "USD") -> Dict[str, Any]:
        """Propose a credit memo for overbilling"""
        print(f"[DEBUG] Proposing credit memo for invoice {invoice_id}, amount {amount}")

        # Find the invoice
        invoice = None
        for inv in self.invoices:
            if inv.get("invoice_id") == invoice_id:
                invoice = inv
                break

        if not invoice:
            return {
                "success": False,
                "error": f"Invoice {invoice_id} not found"
            }

        proposal_id = f"PROP-CM-{uuid.uuid4().hex[:8].upper()}"

        proposal = {
            "action_id": proposal_id,
            "action_type": "credit_memo",
            "invoice_id": invoice_id,
            "plan_id": invoice.get("plan_id"),
            "details": {
                "invoice_id": invoice_id,
                "amount": amount,
                "currency": currency,
                "reason": reason
            },
            "reason": reason,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }

        print(f"[DEBUG] Created proposal: {proposal_id}")

        return {
            "success": True,
            "proposal": proposal,
            "message": f"Credit memo proposal created for {amount} {currency}"
        }

    def propose_plan_amendment(self,
                              plan_id: str,
                              change_set: Dict[str, Any],
                              reason: str) -> Dict[str, Any]:
        """Propose a plan amendment"""
        print(f"[DEBUG] Proposing plan amendment for plan {plan_id}")

        # Get plan details to validate
        plan_result = self.load_plan(plan_id)
        if not plan_result.get("success"):
            return plan_result

        proposal_id = f"PROP-PA-{uuid.uuid4().hex[:8].upper()}"

        proposal = {
            "action_id": proposal_id,
            "action_type": "plan_amendment",
            "plan_id": plan_id,
            "details": {
                "changes": change_set,
                "reason": reason
            },
            "reason": reason,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }

        print(f"[DEBUG] Created proposal: {proposal_id}")

        return {
            "success": True,
            "proposal": proposal,
            "message": f"Plan amendment proposal created for {plan_id}"
        }

    def apply_action(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """Apply a proposed action to the sandbox"""
        action_type = proposal.get("action_type")
        action_id = proposal.get("action_id")

        print(f"[DEBUG] Applying action: {action_id} of type {action_type}")

        try:
            if action_type == "make_good_invoice":
                result = self._apply_make_good_invoice(proposal)
            elif action_type == "credit_memo":
                result = self._apply_credit_memo(proposal)
            elif action_type == "plan_amendment":
                result = self._apply_plan_amendment(proposal)
            else:
                return {
                    "success": False,
                    "error": f"Unknown action type: {action_type}"
                }

            # Log to audit trail
            if result.get("success"):
                self._log_audit(proposal, result)
                print(f"[DEBUG] Action applied successfully: {action_id}")
            else:
                print(f"[DEBUG] Action failed: {result.get('error')}")

            return result

        except Exception as e:
            print(f"[ERROR] Exception applying action: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e)
            }

    def _apply_make_good_invoice(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """Apply make-good invoice to sandbox"""
        print(f"[DEBUG] Applying make-good invoice to sandbox")

        details = proposal["details"]

        # Load existing make-good invoices
        mg_invoices = self._load_json("make_good_invoices.json")
        if not isinstance(mg_invoices, list):
            mg_invoices = []

        print(f"[DEBUG] Current make-good invoices count: {len(mg_invoices)}")

        # Create new invoice
        invoice_id = f"INV-MG-{len(mg_invoices) + 1:04d}"
        new_invoice = {
            "invoice_id": invoice_id,
            "plan_id": proposal["plan_id"],
            "customer_name": proposal.get("customer_name"),
            "amount": details["amount"],
            "currency": details["currency"],
            "reason": details["reason"],
            "issue_date": datetime.now().isoformat(),
            "status": "pending",
            "proposal_id": proposal["action_id"]
        }

        mg_invoices.append(new_invoice)
        print(f"[DEBUG] Created invoice: {invoice_id}")

        # Save to sandbox
        success = self._save_json("make_good_invoices.json", mg_invoices, sandbox=True)

        if success:
            return {
                "success": True,
                "invoice_id": invoice_id,
                "message": f"Make-good invoice {invoice_id} created in sandbox"
            }
        else:
            return {
                "success": False,
                "error": "Failed to save make-good invoice"
            }

    def _apply_credit_memo(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """Apply credit memo to sandbox"""
        print(f"[DEBUG] Applying credit memo to sandbox")

        details = proposal["details"]

        # Load existing credit memos
        credit_memos = self._load_json("credit_memos_applied.json")
        if not isinstance(credit_memos, list):
            credit_memos = []

        print(f"[DEBUG] Current credit memos count: {len(credit_memos)}")

        # Create new credit memo
        memo_id = f"CM-{len(credit_memos) + 1:04d}"
        new_memo = {
            "memo_id": memo_id,
            "invoice_id": details["invoice_id"],
            "plan_id": proposal.get("plan_id"),
            "amount": details["amount"],
            "currency": details["currency"],
            "reason": details["reason"],
            "issue_date": datetime.now().isoformat(),
            "proposal_id": proposal["action_id"]
        }

        credit_memos.append(new_memo)
        print(f"[DEBUG] Created credit memo: {memo_id}")

        # Save to sandbox
        success = self._save_json("credit_memos_applied.json", credit_memos, sandbox=True)

        if success:
            return {
                "success": True,
                "memo_id": memo_id,
                "message": f"Credit memo {memo_id} created in sandbox"
            }
        else:
            return {
                "success": False,
                "error": "Failed to save credit memo"
            }

    def _apply_plan_amendment(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """Apply plan amendment to sandbox"""
        print(f"[DEBUG] Applying plan amendment to sandbox")

        details = proposal["details"]

        # Load existing amendments
        amendments = self._load_json("plan_amendments.json")
        if not isinstance(amendments, list):
            amendments = []

        print(f"[DEBUG] Current plan amendments count: {len(amendments)}")

        # Create new amendment
        amendment_id = f"AMD-{len(amendments) + 1:04d}"
        new_amendment = {
            "amendment_id": amendment_id,
            "plan_id": proposal["plan_id"],
            "changes": details["changes"],
            "reason": details["reason"],
            "effective_date": datetime.now().isoformat(),
            "proposal_id": proposal["action_id"]
        }

        amendments.append(new_amendment)
        print(f"[DEBUG] Created amendment: {amendment_id}")

        # Save to sandbox
        success = self._save_json("plan_amendments.json", amendments, sandbox=True)

        if success:
            return {
                "success": True,
                "amendment_id": amendment_id,
                "message": f"Plan amendment {amendment_id} created in sandbox"
            }
        else:
            return {
                "success": False,
                "error": "Failed to save plan amendment"
            }

    def _log_audit(self, proposal: Dict[str, Any], result: Dict[str, Any]):
        """Log action to audit trail"""
        print(f"[DEBUG] Logging to audit trail")

        audit_log = self._load_json("audit_log.json")
        if not isinstance(audit_log, list):
            audit_log = []

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "action_type": proposal["action_type"],
            "action_id": proposal["action_id"],
            "plan_id": proposal.get("plan_id"),
            "details": proposal["details"],
            "result": result,
            "status": "success" if result.get("success") else "failed"
        }

        audit_log.append(log_entry)
        print(f"[DEBUG] Audit log now has {len(audit_log)} entries")

        self._save_json("audit_log.json", audit_log, sandbox=True)

    def rollback_action(self, action_id: str) -> Dict[str, Any]:
        """Rollback an applied action"""
        print(f"[DEBUG] Rolling back action: {action_id}")

        audit_log = self._load_json("audit_log.json")

        # Find the action in audit log
        action_entry = None
        for entry in reversed(audit_log):
            if entry.get("action_id") == action_id:
                action_entry = entry
                break

        if not action_entry:
            return {
                "success": False,
                "error": f"Action {action_id} not found in audit log"
            }

        action_type = action_entry["action_type"]

        try:
            if action_type == "make_good_invoice":
                result = self._rollback_make_good_invoice(action_entry)
            elif action_type == "credit_memo":
                result = self._rollback_credit_memo(action_entry)
            elif action_type == "plan_amendment":
                result = self._rollback_plan_amendment(action_entry)
            else:
                return {
                    "success": False,
                    "error": f"Unknown action type: {action_type}"
                }

            # Log rollback
            if result.get("success"):
                rollback_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "action": "rollback",
                    "original_action_id": action_id,
                    "result": result
                }
                audit_log.append(rollback_entry)
                self._save_json("audit_log.json", audit_log, sandbox=True)

            return result

        except Exception as e:
            print(f"[ERROR] Exception during rollback: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def _rollback_make_good_invoice(self, action_entry: Dict[str, Any]) -> Dict[str, Any]:
        """Rollback a make-good invoice"""
        result = action_entry.get("result", {})
        invoice_id = result.get("invoice_id")

        if not invoice_id:
            return {
                "success": False,
                "error": "Invoice ID not found in action result"
            }

        # Load and remove the invoice
        mg_invoices = self._load_json("make_good_invoices.json")
        mg_invoices = [inv for inv in mg_invoices if inv.get("invoice_id") != invoice_id]

        self._save_json("make_good_invoices.json", mg_invoices, sandbox=True)

        return {
            "success": True,
            "message": f"Make-good invoice {invoice_id} rolled back"
        }

    def _rollback_credit_memo(self, action_entry: Dict[str, Any]) -> Dict[str, Any]:
        """Rollback a credit memo"""
        result = action_entry.get("result", {})
        memo_id = result.get("memo_id")

        if not memo_id:
            return {
                "success": False,
                "error": "Memo ID not found in action result"
            }

        # Load and remove the credit memo
        credit_memos = self._load_json("credit_memos_applied.json")
        credit_memos = [memo for memo in credit_memos if memo.get("memo_id") != memo_id]

        self._save_json("credit_memos_applied.json", credit_memos, sandbox=True)

        return {
            "success": True,
            "message": f"Credit memo {memo_id} rolled back"
        }

    def _rollback_plan_amendment(self, action_entry: Dict[str, Any]) -> Dict[str, Any]:
        """Rollback a plan amendment"""
        result = action_entry.get("result", {})
        amendment_id = result.get("amendment_id")

        if not amendment_id:
            return {
                "success": False,
                "error": "Amendment ID not found in action result"
            }

        # Load and remove the amendment
        amendments = self._load_json("plan_amendments.json")
        amendments = [amd for amd in amendments if amd.get("amendment_id") != amendment_id]

        self._save_json("plan_amendments.json", amendments, sandbox=True)

        return {
            "success": True,
            "message": f"Plan amendment {amendment_id} rolled back"
        }

    def get_all_alerts(self) -> List[Dict[str, Any]]:
        """Get all detected alerts"""
        print(f"[DEBUG] Getting all alerts")
        alerts = []

        # Check each plan for issues
        for plan in self.billing_plans:
            plan_id = plan.get("plan_id")
            plan_alerts = self._detect_plan_issues(plan)
            alerts.extend(plan_alerts)

        print(f"[DEBUG] Found {len(alerts)} total alerts")
        return alerts

    def _detect_plan_issues(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Detect issues for a specific plan"""
        alerts = []
        plan_id = plan.get("plan_id")
        customer_name = plan.get("customer_name")
        total_value = plan.get("total_value", 0)
        currency = plan.get("currency", "USD")
        cadence = plan.get("cadence", "Monthly")
        start_date = plan.get("start_date")

        # Get all invoices for this plan
        invoices_result = self.query_invoices(plan_id=plan_id)
        invoices = invoices_result.get("invoices", [])

        # Calculate expected billing
        if cadence == "Monthly":
            expected_per_period = total_value / 12
            period_months = 1
        elif cadence == "Quarterly":
            expected_per_period = total_value / 4
            period_months = 3
        elif cadence == "Annual":
            expected_per_period = total_value
            period_months = 12
        else:
            return alerts

        # Check for missing invoices
        if invoices:
            total_invoiced = sum(inv.get("amount_invoiced", 0) for inv in invoices)

            # Simple check: if total invoiced is significantly different from expected
            if abs(total_invoiced - total_value) > expected_per_period / 2:
                severity = "high" if abs(total_invoiced - total_value) > expected_per_period else "medium"

                alerts.append({
                    "alert_id": f"ALT-{plan_id}-001",
                    "severity": severity,
                    "plan_id": plan_id,
                    "customer_name": customer_name,
                    "issue_type": "underbilling" if total_invoiced < total_value else "overbilling",
                    "description": f"Total invoiced ({total_invoiced} {currency}) differs from plan value ({total_value} {currency})",
                    "expected_amount": total_value,
                    "actual_amount": total_invoiced,
                    "currency": currency,
                    "detected_at": datetime.now().isoformat(),
                    "status": "open"
                })
        else:
            # No invoices found
            alerts.append({
                "alert_id": f"ALT-{plan_id}-000",
                "severity": "high",
                "plan_id": plan_id,
                "customer_name": customer_name,
                "issue_type": "missing_invoice",
                "description": f"No invoices found for plan {plan_id}",
                "expected_amount": total_value,
                "actual_amount": 0,
                "currency": currency,
                "detected_at": datetime.now().isoformat(),
                "status": "open"
            })

        return alerts