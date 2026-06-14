import logging
from langgraph.graph import StateGraph, END

from agent.state import AgentState
from agent.tools.eligibility import check_loan_eligibility
from agent.tools.products import suggest_loan_products
from agent.tools.emi import calculate_emi_breakdown
from services.mock_services import (
    get_cibil_report,
    get_bank_statement_analysis,
    get_employment_data
)
from services.sandbox_services import verify_pan, verify_aadhaar
from utils.report_generator import generate_report

logger = logging.getLogger(__name__)


# ── Nodes ─────────────────────────────────────────────────────────────────────

def node_verify_identity(state: AgentState) -> AgentState:
    """
    Node 1 — KYC verification
    Real API calls to sandbox.co.in
    PAN + Aadhaar verified
    """
    try:
        logger.info("Node 1: verify_identity")
        pan     = state.get("pan", "")
        aadhaar = state.get("aadhaar", "")
        kyc_result = {}

        # Real sandbox.co.in API call
        if pan:
            pan_data = verify_pan(pan)
            kyc_result["pan"] = pan_data
            logger.info(f"PAN verified: {pan_data.get('verified')}")

        # Real sandbox.co.in API call
        if aadhaar:
            aadhaar_data = verify_aadhaar(aadhaar)
            kyc_result["aadhaar"] = aadhaar_data
            logger.info(f"Aadhaar verified: {aadhaar_data.get('verified')}")

        return {**state, "kyc_result": kyc_result}

    except Exception as e:
        logger.error(f"Node 1 failed: {e}")
        return {**state, "error": f"Identity verification failed: {str(e)}"}


def node_enrich_from_apis(state: AgentState) -> AgentState:
    """
    Node 2 — Enrich from mock APIs
    Fetches verified financial data
    CIBIL + bank statement + employment
    """
    try:
        logger.info("Node 2: enrich_from_apis")
        pan        = state.get("pan", "")
        kyc_result = state.get("kyc_result", {})

        # MOCK: replace with TransUnion CIBIL API in production
        cibil = get_cibil_report(pan)
        logger.info(f"CIBIL score: {cibil.get('score')}")

        # MOCK: replace with Setu AA / Perfios in production
        bank = get_bank_statement_analysis(pan)
        logger.info(f"Verified salary: {bank.get('average_monthly_salary')}")

        # MOCK: replace with EPFO API in production
        employment = get_employment_data(pan)
        logger.info(f"Employment type: {employment.get('employment_type')}")

        # Build financial profile from verified data + form input
        # Note: income and EMIs come from APIs — NOT from user
        financial_profile = {
            "name":                  kyc_result.get("pan", {}).get("name") or state.get("name"),
            "age":                   _calculate_age(kyc_result.get("pan", {}).get("dob")),
            "employment_type":       employment.get("employment_type", "salaried"),
            "loan_type":             state.get("loan_type"),
            "loan_amount_requested": state.get("loan_amount"),
            "loan_tenure_years":     state.get("loan_tenure_years"),
            "monthly_income":        bank.get("average_monthly_salary", 0),
            "existing_emis":         cibil.get("monthly_emi_obligations", 0)
        }

        return {
            **state,
            "cibil_report":    cibil,
            "bank_analysis":   bank,
            "employment_data": employment,
            "financial_profile": financial_profile
        }

    except Exception as e:
        logger.error(f"Node 2 failed: {e}")
        return {**state, "error": f"Data enrichment failed: {str(e)}"}


def node_check_eligibility(state: AgentState) -> AgentState:
    """
    Node 3 — Eligibility check
    Pure Python FOIR logic
    Uses verified data only — not self reported
    """
    try:
        logger.info("Node 3: check_eligibility")
        result = check_loan_eligibility(
            financial_profile=state.get("financial_profile", {}),
            cibil_report=state.get("cibil_report", {}),
            bank_analysis=state.get("bank_analysis", {})
        )
        logger.info(f"Eligible: {result.get('eligible')} | Score: {result.get('eligibility_score')}")
        return {**state, "eligibility_result": result}

    except Exception as e:
        logger.error(f"Node 3 failed: {e}")
        return {**state, "error": f"Eligibility check failed: {str(e)}"}


def node_suggest_products(state: AgentState) -> AgentState:
    """
    Node 4 — Product matching
    Matches user to top 3 loan products
    """
    try:
        logger.info("Node 4: suggest_products")
        products = suggest_loan_products(
            financial_profile=state.get("financial_profile", {}),
            eligibility_result=state.get("eligibility_result", {})
        )
        logger.info(f"Matched {len(products)} products")
        return {**state, "loan_suggestions": products}

    except Exception as e:
        logger.error(f"Node 4 failed: {e}")
        return {**state, "error": f"Product suggestion failed: {str(e)}"}


def node_calculate_emi(state: AgentState) -> AgentState:
    """
    Node 5 — EMI calculation
    Uses best matched product interest rate
    """
    try:
        logger.info("Node 5: calculate_emi")
        profile     = state.get("financial_profile", {})
        suggestions = state.get("loan_suggestions", [])

        principal    = profile.get("loan_amount_requested", 0)
        tenure_years = profile.get("loan_tenure_years", 1)
        annual_rate  = suggestions[0].get("interest_rate", 11.0) if suggestions else 11.0

        breakdown = calculate_emi_breakdown(
            principal=principal,
            annual_rate=annual_rate,
            tenure_years=tenure_years
        )
        logger.info(f"Monthly EMI: {breakdown.get('monthly_emi')}")
        return {**state, "emi_breakdown": breakdown}

    except Exception as e:
        logger.error(f"Node 5 failed: {e}")
        return {**state, "error": f"EMI calculation failed: {str(e)}"}


def node_generate_report(state: AgentState) -> AgentState:
    """
    Node 6 — Report generation
    Groq LLM generates narrative sections
    Pure Python formats structured data
    """
    try:
        logger.info("Node 6: generate_report")
        report = generate_report(state)
        return {**state, "final_report": report}

    except Exception as e:
        logger.error(f"Node 6 failed: {e}")
        return {**state, "error": f"Report generation failed: {str(e)}"}


def node_rejection_report(state: AgentState) -> AgentState:
    """
    Node 6b — Rejection report
    Groq LLM generates rejection explanation + improvement advice
    """
    try:
        logger.info("Node 6b: rejection_report")
        report = generate_report(state)
        return {**state, "final_report": report}

    except Exception as e:
        logger.error(f"Node 6b failed: {e}")
        return {**state, "error": f"Rejection report failed: {str(e)}"}


# ── Conditional routing ───────────────────────────────────────────────────────

def route_after_eligibility(state: AgentState) -> str:
    if state.get("error"):
        return "rejection"
    if state.get("eligibility_result", {}).get("eligible"):
        return "eligible"
    return "rejection"


def route_after_error(state: AgentState) -> str:
    if state.get("error"):
        return "rejection"
    return "continue"


# ── Build Graph ───────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    # ── Add nodes ─────────────────────────────────────────────────────────────
    graph.add_node("verify_identity",   node_verify_identity)
    graph.add_node("enrich_apis",       node_enrich_from_apis)
    graph.add_node("check_eligibility", node_check_eligibility)
    graph.add_node("suggest_products",  node_suggest_products)
    graph.add_node("calculate_emi",     node_calculate_emi)
    graph.add_node("generate_report",   node_generate_report)
    graph.add_node("rejection_report",  node_rejection_report)

    # ── Entry point ───────────────────────────────────────────────────────────
    graph.set_entry_point("verify_identity")

    # ── Edges ─────────────────────────────────────────────────────────────────
    graph.add_conditional_edges(
        "verify_identity",
        route_after_error,
        {
            "continue":  "enrich_apis",
            "rejection": "rejection_report"
        }
    )

    graph.add_conditional_edges(
        "enrich_apis",
        route_after_error,
        {
            "continue":  "check_eligibility",
            "rejection": "rejection_report"
        }
    )

    graph.add_conditional_edges(
        "check_eligibility",
        route_after_eligibility,
        {
            "eligible":  "suggest_products",
            "rejection": "rejection_report"
        }
    )

    graph.add_edge("suggest_products", "calculate_emi")
    graph.add_edge("calculate_emi",    "generate_report")
    graph.add_edge("generate_report",  END)
    graph.add_edge("rejection_report", END)

    return graph.compile()


# ── Compiled graph singleton ──────────────────────────────────────────────────
agent_graph = build_graph()


# ── Helper ────────────────────────────────────────────────────────────────────
def _calculate_age(dob: str) -> int:
    """Calculates age from DOB string (YYYY-MM-DD)"""
    if not dob:
        return 0
    try:
        from datetime import date
        dob_date = date.fromisoformat(dob)
        today    = date.today()
        return today.year - dob_date.year - (
            (today.month, today.day) < (dob_date.month, dob_date.day)
        )
    except Exception:
        return 0


# ── Public entry point ────────────────────────────────────────────────────────
async def run_agent(
    name: str,
    pan: str,
    aadhaar: str,
    loan_type: str,
    loan_amount: float,
    loan_tenure_years: int
) -> dict:
    """
    Called by loan_router.py
    Initializes state and runs full LangGraph agent
    Returns final result dict
    """
    initial_state: AgentState = {
        "name":              name,
        "pan":               pan.upper().strip(),
        "aadhaar":           aadhaar,
        "loan_type":         loan_type,
        "loan_amount":       loan_amount,
        "loan_tenure_years": loan_tenure_years,
        "consent":           True,
        "kyc_result":        None,
        "financial_profile": None,
        "cibil_report":      None,
        "bank_analysis":     None,
        "employment_data":   None,
        "eligibility_result": None,
        "loan_suggestions":  None,
        "emi_breakdown":     None,
        "final_report":      None,
        "error":             None
    }

    logger.info(f"Agent started | PAN: {pan} | loan: {loan_type} | amount: {loan_amount}")

    final_state = await agent_graph.ainvoke(initial_state)

    return {
        "profile":          final_state.get("financial_profile"),
        "kyc":              final_state.get("kyc_result"),
        "cibil":            final_state.get("cibil_report"),
        "bank_analysis":    final_state.get("bank_analysis"),
        "eligibility":      final_state.get("eligibility_result"),
        "loan_suggestions": final_state.get("loan_suggestions"),
        "emi_breakdown":    final_state.get("emi_breakdown"),
        "final_report":     final_state.get("final_report"),
        "error":            final_state.get("error")
    }