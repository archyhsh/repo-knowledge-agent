import re
import hashlib

class ASTEngine:
    # Language constructs that are safe to COMPLETELY ignore as logic edges
    # (These are too low-level to be useful in a business logic graph)
    PYTHON_IGNORE = {
        'print', 'len', 'range', 'enumerate', 'zip', 'sum', 'min', 'max', 'any', 'all',
        'dict', 'list', 'set', 'tuple', 'str', 'int', 'float', 'bool', 'type', 'isinstance',
        'is', 'in', 'not', 'and', 'or'
    }
    
    TS_IGNORE = {
        'Object', 'Array', 'String', 'Number', 'Boolean', 'Promise', 'JSON', 'Math'
    }

    # Builtins that should be tracked but tagged as BUILTIN to avoid confusion with project symbols
    PYTHON_BUILTINS = {
        'id', 'open', 'iter', 'next', 'abs', 'round', 'hash', 'callable', 'vars', 'dir'
    }
    
    TS_BUILTINS = {
        'console', 'window', 'document', 'process', 'global', 'setTimeout', 'setInterval'
    }
    
    DYNAMIC_DISPATCH = {'getattr', 'setattr', 'hasattr'}
    HOF = {'map', 'filter', 'reduce', 'apply', 'call', 'bind'}
    REACT_HOOKS = {'useState', 'useEffect', 'useMemo', 'useCallback', 'useContext', 'useReducer', 'useRef'}
    
    # Event driven patterns
    EVENT_TRIGGER = {'notify_subscribers', 'emit', 'dispatch'}
    EVENT_HANDLER_DECORATORS = {'on_event', 'subscribe', 'listen'}

    @staticmethod
    def clean_docstring(doc):
        if not doc:
            return ""
        doc = re.sub(r'\s+', ' ', doc)
        doc = doc.replace('"""', '').replace("'''", "")
        return doc.strip()

    @staticmethod
    def calculate_sig_hash(parent_context, name, params, return_type):
        sig_base = f"{parent_context}.{name}({params})->{return_type}"
        return hashlib.md5(sig_base.encode('utf8')).hexdigest()

    CLOSURE_NAMES = {'wrapper', 'decorator', 'inner', 'wrapped', 'func_wrapper'}

    @staticmethod
    def is_closure(name, parent_context, parent_type):
        if name in ASTEngine.CLOSURE_NAMES:
            return True
        if parent_context != 'global' and parent_type != 'class':
            return True
        return False

    def categorize_call(self, name, lang, imports):
        base_name = name.split('.')[0]
        
        if lang == 'python':
            if name in self.PYTHON_IGNORE:
                return 'ignore', None
            if name in self.PYTHON_BUILTINS:
                return 'builtin', 'lang'
            if name in self.DYNAMIC_DISPATCH:
                return 'dynamic', 'opaque'
            if name in self.HOF:
                return 'project', 'hof'
            if name in self.EVENT_TRIGGER:
                return 'project', 'event_trigger'
        elif lang in ['typescript', 'tsx']:
            if name in self.TS_IGNORE:
                return 'ignore', None
            if base_name in self.TS_BUILTINS:
                return 'builtin', 'lang'
            if name in self.REACT_HOOKS:
                return 'project', 'hook'
            if name in self.HOF:
                return 'project', 'hof'
            if name in self.EVENT_TRIGGER:
                return 'project', 'event_trigger'
        
        if name.startswith('super.') or '.super.' in name:
            return 'project', 'inheritance'

        # Stdlib/External detection
        for imp in imports:
            if base_name in imp['text']:
                return 'external', None
        
        if '.' in name and not (name.startswith('self.') or name.startswith('this.') or name.startswith('super.')):
            return 'external', None
            
        return 'project', None

    def resolve_dynamic_dispatch(self, call_node, lang):
        """
        Tries to resolve getattr(obj, "method") -> "method"
        """
        if lang != 'python':
            return None
        
        # We need the node structure. This will be handled in extractor to access child nodes.
        return None

    def resolve_super_call(self, call_node, parent_class_data, lang):
        if lang != 'python' or not parent_class_data:
            return None
        
        text = call_node.text.decode('utf8')
        if 'super().' in text:
            match = re.search(r'super\(\)\.(\w+)', text)
            if match:
                method_name = match.group(1)
                if parent_class_data.get('inheritance'):
                    base_class = parent_class_data['inheritance'][0]
                    return f"{base_class}.{method_name}"
                return f"super.{method_name}" # Fallback if base class unknown
        return None
