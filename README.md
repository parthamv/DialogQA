# DialogQA

**DialogQA** is a comprehensive conversation evaluation framework designed to test and validate dialog systems (chatbots, AI assistants, conversational APIs) against realistic multi-turn conversation scenarios. It provides enterprise-grade evaluation capabilities with advanced metrics, cost tracking, and synthetic data generation.

## What is DialogQA For?

### 🎯 **Core Purpose**
DialogQA helps you systematically evaluate how well your conversational AI systems perform in real-world scenarios by:

- **Testing Multi-Turn Conversations**: Simulate realistic user interactions with predefined conversation flows
- **Measuring Goal Achievement**: Track whether conversations successfully accomplish their intended objectives
- **Quality Assurance**: Validate responses contain expected content and maintain conversation quality
- **Performance Monitoring**: Monitor latency, token usage, and cost across conversation scenarios
- **A/B Testing**: Compare different system prompts, models, or configurations side-by-side

### 🏗️ **Key Features**

**1. Scenario-Based Testing**
- Define conversation scenarios with personas (age, culture, communication style)
- Multi-step dialog flows with expected responses and goal progression
- Support for diverse use cases: customer support, banking, e-commerce, etc.

**2. Advanced Evaluation Metrics**
- **Built-in Metrics**: Content validation (`contains`), goal progress tracking
- **DeepEval Integration**: 15+ AI-powered metrics including answer relevancy, faithfulness, contextual precision, bias detection, toxicity screening
- **Agent/Tool Evaluation**: Validate tool usage sequences and function call correctness

**3. Multi-Modal System Support**
- **HTTP APIs**: Test REST-based chatbot endpoints
- **WebSocket**: Real-time conversation systems
- **OpenAI Integration**: Direct evaluation of GPT models
- **Echo Mode**: Development testing without external dependencies

**4. Synthetic Data Generation**
- **Paraphrase Generation**: Automatically create conversation variants using OpenAI or heuristic methods
- **Style Adaptation**: Generate conversations in different styles (polite, slangy, formal)
- **Localization**: Create locale-specific variants (en-US, en-GB, etc.)
- **Noise Injection**: Test robustness with intentional typos and errors

**5. Enterprise Features**
- **Budget Controls**: Set limits for latency, token usage, and cost
- **Performance Tracking**: Monitor response times and resource consumption
- **Report Generation**: Detailed HTML and JSON reports with visualizations
- **Dashboard UI**: Modern React-based interface for running evaluations and viewing results

### 🎭 **Persona-Driven Testing**
Test your system against diverse user profiles:
```json
{
  "persona": {
    "name": "Alex",
    "age_group": "teen",
    "culture": "US", 
    "style": "slangy"
  }
}
```

### 📊 **Comprehensive Reporting**
- Goal achievement rates and conversation scores
- Cost analysis and budget compliance
- Performance metrics (latency, tokens, success rates)
- DeepEval metric scores for quality assessment
- Comparative analysis between different configurations

### 🚀 **Use Cases**

**Customer Support Testing**
- Validate support bots handle common inquiries correctly
- Test escalation flows and information gathering
- Measure customer satisfaction through conversation quality

**Financial Services**
- Test banking chatbots for account inquiries, transaction processing
- Validate security and compliance in sensitive conversations
- Monitor cost-effectiveness of automated support

**E-commerce**
- Test product recommendation and shopping assistance
- Validate order processing and customer service flows
- A/B test different conversation strategies

**AI Assistant Development**
- Evaluate task completion rates across different domains
- Test tool usage and function calling accuracy
- Monitor conversation coherence and helpfulness

### 🔧 **Integration Ready**
- CLI for CI/CD pipeline integration
- Programmatic API for custom workflows
- Docker-ready for containerized environments
- Extensive configuration options for enterprise deployment

DialogQA bridges the gap between development and production by providing rigorous, automated testing for conversational AI systems, ensuring they meet quality, performance, and cost requirements before deployment.

---

## Quickstart:

1) Create venv and install backend deps

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2) Start the dashboard backend (FastAPI)

```bash
python -m dialogqa.cli dashboard --host 127.0.0.1 --port 8000
```

3) Start the React (Next.js) UI

```bash
cd dashboard-ui
npm install
npm run dev
```

Open http://localhost:3000 to use the modern UI. It posts to the backend at http://127.0.0.1:8000/run and shows the backend report page. 