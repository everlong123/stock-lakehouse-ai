import sys
sys.path.insert(0,'backend')
from app.agent.tool_registry import TOOL_DESCRIPTIONS, openai_tools
print('descriptions',len(TOOL_DESCRIPTIONS),'openai',len(openai_tools()))
print('\n'.join(TOOL_DESCRIPTIONS))
