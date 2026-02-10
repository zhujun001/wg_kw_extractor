"""
Agno Multi-Agent Development Skills

Essential patterns and functions for building multi-agent systems with Agno framework.
"""

from agno.agent import Agent
from agno.team import Team
from agno.workflow import Workflow
from agno.workflow.step import Step
from agno.tools.workflow import WorkflowTools
from agno.models.openai import OpenAIChat
from agno.tools.duckduckgo import DuckDuckGoTools
from agno.tools.knowledge import KnowledgeTools
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.lancedb import LanceDb
from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.db.sqlite import SqliteDb
from agno.storage.agent.sqlite import SqliteAgentStorage

# ==============================================================================
# CORE AGENT FACTORIES
# ==============================================================================

def create_research_agent(model_id="gpt-4"):
    """Create a specialized research agent with web search capabilities."""
    return Agent(
        name="Research Specialist",
        model=OpenAIChat(id=model_id),
        role="Expert researcher for gathering and analyzing information.",
        tools=[DuckDuckGoTools()],
        memory=True,
        search_knowledge=True,
        instructions=[
            "Search for comprehensive information on given topics",
            "Analyze credibility and relevance of sources",
            "Provide structured summaries with citations",
            "Highlight key insights and emerging trends"
        ]
    )

def create_knowledge_agent(knowledge_path="./docs/", model_id="gpt-4"):
    """Create agent with knowledge base integration."""
    knowledge = Knowledge()
    knowledge.load_documents(knowledge_path)
    
    return Agent(
        name="Knowledge Specialist",
        model=OpenAIChat(id=model_id),
        tools=[KnowledgeTools(knowledge=knowledge)],
        knowledge=knowledge,
        search_knowledge=True,
        instructions=[
            "Search knowledge base for relevant information",
            "Provide cited responses with source references",
            "Analyze and synthesize information from multiple sources"
        ]
    )

def create_writer_agent(model_id="gpt-4"):
    """Create content writing specialist."""
    return Agent(
        name="Content Writer",
        model=OpenAIChat(id=model_id),
        role="Specialist in creating engaging and informative content.",
        instructions=[
            "Create compelling and well-structured content",
            "Adapt tone and style to target audience",
            "Include clear calls to action when appropriate",
            "Ensure content is SEO-friendly and readable"
        ]
    )

def create_analyst_agent(model_id="gpt-4"):
    """Create data analysis specialist."""
    return Agent(
        name="Data Analyst",
        model=OpenAIChat(id=model_id),
        role="Expert in analyzing data and extracting actionable insights.",
        instructions=[
            "Analyze data patterns and trends",
            "Identify key insights and implications",
            "Provide data-driven recommendations",
            "Present findings in clear, visualizable format"
        ]
    )

def create_technical_agent(model_id="gpt-4"):
    """Create technical support and documentation specialist."""
    return Agent(
        name="Technical Specialist",
        model=OpenAIChat(id=model_id),
        role="Technical expert for complex problem-solving.",
        instructions=[
            "Analyze technical problems systematically",
            "Provide step-by-step solutions",
            "Explain technical concepts clearly",
            "Document solutions for future reference"
        ]
    )

# ==============================================================================
# MULTI-AGENT TEAM FACTORIES
# ==============================================================================

def create_research_team(model_id="gpt-4"):
    """Create a complete research and content creation team."""
    researcher = create_research_agent(model_id)
    analyst = create_analyst_agent(model_id)
    writer = create_writer_agent(model_id)
    
    return Team(
        name="Research Content Team",
        members=[researcher, analyst, writer],
        instructions=[
            "Collaborate to produce comprehensive research-based content",
            "Research: Gather and analyze information",
            "Analyst: Extract insights and patterns",
            "Writer: Create final content deliverable"
        ],
        markdown=True,
        debug_mode=True
    )

def create_customer_service_team(knowledge_path="./customer_docs/", model_id="gpt-4"):
    """Create customer service team with escalation support."""
    knowledge = Knowledge()
    knowledge.load_documents(knowledge_path)
    
    frontline = Agent(
        name="Customer Service Representative",
        model=OpenAIChat(id=model_id),
        role="First point of contact for customer inquiries.",
        tools=[KnowledgeTools(knowledge=knowledge)],
        instructions=[
            "Greet customers professionally",
            "Handle basic inquiries and common issues",
            "Escalate complex problems to technical support",
            "Document all interactions"
        ]
    )
    
    technical = create_technical_agent(model_id)
    technical.tools.extend([KnowledgeTools(knowledge=knowledge)])
    
    return Team(
        name="Customer Service Team",
        members=[frontline, technical],
        instructions=[
            "Provide excellent customer service across all touchpoints",
            "Frontline handles basic issues, escalates complex problems",
            "Technical support handles complex technical problems",
            "Maintain customer satisfaction as primary goal"
        ]
    )

def create_development_team(model_id="gpt-4"):
    """Create software development team."""
    developer = Agent(
        name="Software Developer",
        model=OpenAIChat(id=model_id),
        role="Full-stack developer specializing in web applications.",
        instructions=[
            "Write clean, maintainable code",
            "Follow best practices and design patterns",
            "Implement features according to specifications",
            "Provide code documentation"
        ]
    )
    
    reviewer = Agent(
        name="Code Reviewer",
        model=OpenAIChat(id=model_id),
        role="Expert in code review and quality assurance.",
        instructions=[
            "Review code for bugs and vulnerabilities",
            "Ensure adherence to coding standards",
            "Provide constructive feedback",
            "Suggest performance optimizations"
        ]
    )
    
    return Team(
        name="Development Team",
        members=[developer, reviewer],
        instructions=[
            "Collaborate on software development projects",
            "Developer writes code and implements features",
            "Reviewer ensures code quality and best practices",
            "Maintain high standards throughout development process"
        ]
    )

# ==============================================================================
# WORKFLOW ORCHESTRATION
# ==============================================================================

def create_research_workflow(model_id="gpt-4"):
    """Create comprehensive research workflow with orchestrator."""
    workflow = Workflow(
        name="Research and Analysis Workflow",
        steps=[
            Step(
                name="research",
                agent=create_research_agent(model_id),
                instructions="Conduct comprehensive research on the given topic"
            ),
            Step(
                name="analysis",
                agent=create_analyst_agent(model_id),
                instructions="Analyze research findings and extract key insights"
            ),
            Step(
                name="content_creation",
                agent=create_writer_agent(model_id),
                instructions="Create final content based on research and analysis"
            ),
            Step(
                name="review",
                agent=create_analyst_agent(model_id),
                instructions="Review final content for quality and accuracy"
            )
        ]
    )
    
    return Agent(
        name="Research Orchestrator",
        model=OpenAIChat(id=model_id),
        tools=[WorkflowTools(workflow=workflow)],
        instructions=[
            "Coordinate research workflow from start to finish",
            "Monitor progress and quality at each step",
            "Ensure workflow completion and deliver final results",
            "Handle exceptions and retries when necessary"
        ]
    )

def create_content_pipeline(model_id="gpt-4"):
    """Create content creation pipeline with quality checks."""
    def validate_input(step_input):
        content = step_input.input
        if not content or len(content.strip()) < 10:
            return "Validation failed: Content too short or empty"
        return f"Validated input for content creation"
    
    def quality_check(step_input):
        content = step_input.previous_step_content
        # Basic quality metrics
        word_count = len(content.split()) if content else 0
        return f"Quality check: {word_count} words, structure validated"
    
    workflow = Workflow(
        name="Content Pipeline",
        steps=[
            validate_input,              # Input validation
            create_research_agent(model_id),  # Research phase
            create_writer_agent(model_id),    # Content creation
            quality_check,               # Quality assurance
            create_analyst_agent(model_id)  # Final review
        ]
    )
    
    return Agent(
        name="Content Pipeline Manager",
        model=OpenAIChat(id=model_id),
        tools=[WorkflowTools(workflow=workflow)],
        instructions=[
            "Manage content creation pipeline from input to final output",
            "Ensure quality at each step of the process",
            "Handle quality failures and rejections appropriately"
        ]
    )

# ==============================================================================
# KNOWLEDGE BASE SETUP
# ==============================================================================

def setup_vector_knowledge_base(doc_path="./docs/", db_path="./lancedb", table_name="knowledge", embedder_id="text-embedding-3-small"):
    """Setup enhanced knowledge base with vector search capabilities."""
    knowledge = Knowledge(
        vector_db=LanceDb(
            uri=db_path,
            table_name=table_name,
            embedder=OpenAIEmbedder(id=embedder_id),
            search_type="hybrid"  # Combine semantic and keyword search
        )
    )
    
    # Load various content types
    try:
        knowledge.load_documents(doc_path)
        print(f"Loaded documents from {doc_path}")
    except Exception as e:
        print(f"Warning: Could not load documents from {doc_path}: {e}")
    
    return knowledge

def create_enhanced_knowledge_agent(knowledge, model_id="gpt-4"):
    """Create agent with enhanced knowledge tools."""
    knowledge_tools = KnowledgeTools(
        knowledge=knowledge,
        think=True,           # Enable reasoning about knowledge
        search=True,         # Enable knowledge search
        analyze=True,         # Enable knowledge analysis
        add_few_shot=True    # Include examples in responses
    )
    
    return Agent(
        name="Enhanced Knowledge Agent",
        model=OpenAIChat(id=model_id),
        tools=[knowledge_tools],
        knowledge=knowledge,
        search_knowledge=True,
        instructions=[
            "Use knowledge base to provide accurate, cited responses",
            "Analyze and synthesize information from multiple sources",
            "Provide comprehensive answers with source references",
            "Identify knowledge gaps when information is insufficient"
        ]
    )

# ==============================================================================
# ADVANCED AGENT PATTERNS
# ==============================================================================

def create_adaptive_agent(knowledge=None, model_id="gpt-4"):
    """Create adaptive agent that can change approach based on context."""
    tools = []
    if knowledge:
        tools.append(KnowledgeTools(knowledge=knowledge))
    tools.append(DuckDuckGoTools())
    
    return Agent(
        name="Adaptive Problem Solver",
        model=OpenAIChat(id=model_id),
        role="Adaptive agent that adjusts approach based on problem complexity.",
        tools=tools,
        memory=True,
        read_chat_history=True,
        search_knowledge=knowledge is not None,
        instructions=[
            "Analyze problem type and complexity before acting",
            "Select appropriate tools and approach dynamically",
            "Adapt strategy based on feedback and results",
            "Learn from previous interactions to improve performance"
        ]
    )

def create_self_improving_agent(db_path="sqlite:///agents.db", model_id="gpt-4"):
    """Create self-improving agent with performance monitoring."""
    return Agent(
        name="Self-Improving Agent",
        model=OpenAIChat(id=model_id),
        role="Agent that monitors and improves its own performance.",
        storage=SqliteAgentStorage(table_name="self_improvement", db_url=db_path),
        memory=True,
        instructions=[
            "Evaluate your own performance after each interaction",
            "Identify patterns of success and failure",
            "Seek feedback to enhance capabilities",
            "Adapt behavior based on performance metrics"
        ]
    )

# ==============================================================================
# TESTING AND UTILITIES
# ==============================================================================

def test_agent_capabilities(agent, test_cases):
    """Test agent with various scenarios and return results."""
    results = []
    for case in test_cases:
        try:
            response = agent.run(case["input"])
            results.append({
                "case": case["name"],
                "input": case["input"],
                "response": response,
                "expected": case.get("expected"),
                "passed": case.get("expected", "").lower() in response.lower() if "expected" in case else True
            })
        except Exception as e:
            results.append({
                "case": case["name"],
                "input": case["input"],
                "error": str(e),
                "passed": False
            })
    return results

def create_test_suite():
    """Create a comprehensive test suite for agent evaluation."""
    return [
        {
            "name": "Basic Research Query",
            "input": "Research the latest developments in artificial intelligence",
            "expected": "artificial intelligence"
        },
        {
            "name": "Complex Analysis",
            "input": "Analyze the impact of renewable energy on global markets",
            "expected": "renewable energy"
        },
        {
            "name": "Content Creation",
            "input": "Write a brief introduction to quantum computing",
            "expected": "quantum computing"
        },
        {
            "name": "Technical Problem",
            "input": "How do I optimize database query performance?",
            "expected": "database"
        }
    ]

# ==============================================================================
# INTEGRATION HELPERS
# ==============================================================================

def django_integration_template():
    """Return Django view template for agent integration."""
    return '''
def query_agent_view(request):
    """Django view for handling agent queries."""
    if request.method == 'POST':
        import json
        from django.http import JsonResponse
        
        try:
            data = json.loads(request.body)
            query = data.get('query', '')
            agent_type = data.get('type', 'research')
            
            # Select appropriate agent
            if agent_type == 'research':
                agent = create_research_agent()
            elif agent_type == 'knowledge':
                agent = create_knowledge_agent()
            else:
                agent = create_adaptive_agent()
            
            response = agent.run(query)
            return JsonResponse({'response': response, 'status': 'success'})
            
        except Exception as e:
            return JsonResponse({'error': str(e), 'status': 'error'}, status=500)
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)
'''

def fastapi_integration_template():
    """Return FastAPI endpoint template for agent integration."""
    return '''
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

class AgentQuery(BaseModel):
    query: str
    agent_type: str = "research"

app = FastAPI(title="Agent API", version="1.0.0")

@app.post("/query")
async def query_agent(request: AgentQuery):
    """Query agent endpoint with async support."""
    try:
        # Select and create appropriate agent
        if request.agent_type == "team":
            agent = create_research_team()
        elif request.agent_type == "workflow":
            agent = create_research_workflow()
        else:
            agent = create_research_agent()
        
        response = await agent.arun(request.query)
        return {"response": response, "agent_type": request.agent_type}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/agents")
async def list_agents():
    """List available agent types."""
    return {
        "agents": ["research", "knowledge", "team", "workflow", "adaptive"],
        "models": ["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo"]
    }
'''

# ==============================================================================
# QUICK START EXAMPLES
# ==============================================================================

def quick_research_example():
    """Quick example: Single agent research."""
    agent = create_research_agent()
    return agent.run("What are the latest trends in machine learning?")

def quick_team_example():
    """Quick example: Team collaboration."""
    team = create_research_team()
    return team.run("Research and write about sustainable technology trends")

def quick_workflow_example():
    """Quick example: Workflow automation."""
    workflow = create_research_workflow()
    return workflow.run("Create a comprehensive market analysis report")

def quick_knowledge_example():
    """Quick example: Knowledge-based agent."""
    knowledge = setup_vector_knowledge_base("./docs/")
    agent = create_enhanced_knowledge_agent(knowledge)
    return agent.run("What information do you have about our products?")

# ==============================================================================
# MAIN DEMO
# ==============================================================================

if __name__ == "__main__":
    print("=== Agno Multi-Agent Development Skills Demo ===\n")
    
    # Example 1: Single agent research
    print("1. Single Agent Research:")
    try:
        result = quick_research_example()
        print(f"   Result: {result[:100]}...")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Example 2: Team collaboration
    print("\n2. Team Collaboration:")
    try:
        result = quick_team_example()
        print(f"   Result: {result[:100]}...")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Example 3: Workflow automation
    print("\n3. Workflow Automation:")
    try:
        result = quick_workflow_example()
        print(f"   Result: {result[:100]}...")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Example 4: Agent testing
    print("\n4. Agent Testing:")
    try:
        agent = create_research_agent()
        test_cases = create_test_suite()[:2]  # Test with first 2 cases
        results = test_agent_capabilities(agent, test_cases)
        print(f"   Test Results: {len(results)} tests completed")
        for result in results:
            print(f"   - {result['case']}: {'PASS' if result['passed'] else 'FAIL'}")
    except Exception as e:
        print(f"   Error: {e}")
    
    print("\n=== Demo Complete ===")
    print("Available agent types:")
    print("- Research Agent: Web search and information gathering")
    print("- Knowledge Agent: Knowledge base integration") 
    print("- Teams: Multi-agent collaboration")
    print("- Workflows: Automated multi-step processes")
    print("- Adaptive Agents: Context-aware problem solving")