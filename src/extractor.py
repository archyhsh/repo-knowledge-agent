import tree_sitter_languages
from tree_sitter import Parser
import hashlib
import re
from ast_engine import ASTEngine

class CodeExtractor:
    def __init__(self, language_name):
        self.language_name = language_name
        self.language = tree_sitter_languages.get_language(language_name)
        self.parser = Parser()
        self.parser.set_language(self.language)
        self.queries = self._get_queries()
        self.engine = ASTEngine()

    def _get_queries(self):
        if self.language_name == 'python':
            return {
                'symbols': self.language.query("""
                    (function_definition) @func
                    (class_definition) @class
                    (decorator) @decorator
                """),
                'imports': self.language.query("""
                    (import_from_statement) @import
                    (import_statement) @import
                """),
                'calls': self.language.query("""
                    (call
                        function: [
                            (identifier) @call_name
                            (attribute 
                                object: [
                                    (call function: (identifier) @super_call)
                                    (identifier)
                                    (attribute)
                                ]
                                attribute: (identifier) @call_name)
                        ]
                    ) @call
                """)
            }
        elif self.language_name in ['typescript', 'tsx']:
            return {
                'symbols': self.language.query("""
                    (function_declaration) @func
                    (method_definition) @func
                    (class_declaration) @class
                    (interface_declaration) @class
                    (decorator) @decorator
                """),
                'imports': self.language.query("""
                    (import_statement) @import
                """),
                'calls': self.language.query("""
                    (call_expression
                        function: [
                            (identifier) @call_name
                            (member_expression property: (property_identifier) @call_name)
                        ]
                    ) @call
                """)
            }
        return {}

    def extract(self, code_bytes):
        tree = self.parser.parse(code_bytes)
        root_node = tree.root_node
        
        results = {
            'functions': [],
            'classes': [],
            'imports': []
        }

        # 1. Extract imports
        import_captures = self.queries['imports'].captures(root_node)
        for node, _ in import_captures:
            results['imports'].append({
                'text': node.text.decode('utf8'),
                'start_point': node.start_point,
                'end_point': node.end_point
            })

        # 2. Extract Symbols (Pass 1: Discover nodes)
        symbol_captures = self.queries['symbols'].captures(root_node)
        node_map = {}

        for node, tag in symbol_captures:
            if tag in ['func', 'class']:
                if node not in node_map:
                    node_map[node] = {
                        'type': tag, 'name': '', 'params': '', 'return_type': '',
                        'docstring': '', 'decorators': [], 'inheritance': [],
                        'interfaces': [], 'calls': [], 'node': node,
                        'parent_context': 'global', 'parent_type': 'global', 'abstract': False
                    }

        # Pass 2: Fill data using node properties
        for node, tag in symbol_captures:
            if tag in ['func', 'class']:
                for child in node.children:
                    if child.type == 'identifier' or child.type == 'property_identifier' or child.type == 'type_identifier':
                        node_map[node]['name'] = child.text.decode('utf8')
                    elif child.type in ['parameters', 'formal_parameters']:
                        node_map[node]['params'] = child.text.decode('utf8')
                    elif child.type == 'type':
                        node_map[node]['return_type'] = child.text.decode('utf8')
                    elif child.type == 'type_annotation':
                        node_map[node]['return_type'] = child.text.decode('utf8')
                    elif child.type in ['block', 'statement_block', 'class_body']:
                        if self.language_name == 'python' and child.type == 'block':
                            if len(child.children) > 0:
                                first = child.children[0]
                                if first.type == 'expression_statement' and len(first.children) > 0 and first.children[0].type == 'string':
                                    doc = first.children[0].text.decode('utf8').strip('"\'')
                                    node_map[node]['docstring'] = self.engine.clean_docstring(doc)
                
                p = node.parent
                while p:
                    if p in node_map:
                        node_map[node]['parent_context'] = node_map[p]['name']
                        node_map[node]['parent_type'] = node_map[p]['type']
                        break
                    p = p.parent
            
            elif tag == 'decorator':
                text = node.text.decode('utf8')
                event_name = None
                for handler_dec in self.engine.EVENT_HANDLER_DECORATORS:
                    if handler_dec in text:
                        match = re.search(r'\(["\'](.+?)["\']\)', text)
                        if match:
                            event_name = match.group(1)
                            break
                
                p = node.parent
                if p.type == 'decorated_definition':
                    for child in p.children:
                        if child in node_map:
                            node_map[child]['decorators'].append(text)
                            if event_name:
                                node_map[child]['calls'].append({
                                    'name': f"on_event('{event_name}')",
                                    'line': node.start_point[0] + 1,
                                    'type': 'project',
                                    'tag': 'event_handler'
                                })
                            if 'abstractmethod' in text:
                                node_map[child]['abstract'] = True
                elif p in node_map:
                    node_map[p]['decorators'].append(text)
                    if event_name:
                         node_map[p]['calls'].append({
                                    'name': f"on_event('{event_name}')",
                                    'line': node.start_point[0] + 1,
                                    'type': 'project',
                                    'tag': 'event_handler'
                                })
                    if 'abstractmethod' in text:
                        node_map[p]['abstract'] = True
            
            if tag == 'class':
                for child in node.children:
                    if child.type == 'argument_list':
                        for sub in child.children:
                            if sub.type == 'identifier':
                                name = sub.text.decode('utf8')
                                node_map[node]['inheritance'].append(name)
                                if name in ['ABC', 'Protocol']:
                                    node_map[node]['abstract'] = True
                    elif child.type == 'class_heritage':
                        for sub in child.children:
                            if sub.type == 'extends_clause':
                                for gs in sub.children:
                                    if gs.type in ['identifier', 'type_identifier']:
                                        node_map[node]['inheritance'].append(gs.text.decode('utf8'))
                            elif sub.type == 'implements_clause':
                                for gs in sub.children:
                                    if gs.type == 'type_identifier':
                                        node_map[node]['interfaces'].append(gs.text.decode('utf8'))

        # 3. Associate Calls
        call_captures = self.queries['calls'].captures(root_node)
        for node, tag in call_captures:
            if tag == 'call_name':
                call_node = node.parent
                while call_node and call_node.type not in ['call', 'call_expression']:
                    call_node = call_node.parent
                
                if call_node:
                    p = call_node.parent
                    is_in_decorator = False
                    while p:
                        if p.type == 'decorator':
                            is_in_decorator = True
                            break
                        p = p.parent
                    if is_in_decorator:
                        continue

                    symbol_node = call_node.parent
                    while symbol_node and symbol_node not in node_map:
                        symbol_node = symbol_node.parent
                    
                    if symbol_node:
                        name = node.text.decode('utf8')
                        if name == 'super' and call_node.parent and call_node.parent.type == 'attribute':
                            continue

                        call_tag = None
                        if self.language_name == 'python':
                            class_node = symbol_node.parent
                            while class_node and (class_node not in node_map or node_map[class_node]['type'] != 'class'):
                                class_node = class_node.parent
                            resolved = self.engine.resolve_super_call(call_node, node_map.get(class_node), self.language_name)
                            if resolved:
                                name = resolved
                                call_tag = 'inheritance'
                        
                        if name in ['getattr', 'setattr', 'hasattr'] and self.language_name == 'python':
                            arg_list = None
                            for child in call_node.children:
                                if child.type == 'argument_list':
                                    arg_list = child
                                    break
                            if arg_list and len(arg_list.children) >= 4:
                                for sub in arg_list.children:
                                    if sub.type == 'string':
                                        attr_name = sub.text.decode('utf8').strip('"\'')
                                        name = f"{name}(..., '{attr_name}')"
                                        call_tag = 'dynamic'
                                        break
                            if not call_tag:
                                call_tag = 'opaque'

                        if name in self.engine.EVENT_TRIGGER:
                            arg_list = None
                            for child in call_node.children:
                                if child.type in ['argument_list', 'arguments']:
                                    arg_list = child
                                    break
                            if arg_list:
                                for sub in arg_list.children:
                                    if sub.type == 'string':
                                        event_name = sub.text.decode('utf8').strip('"\'')
                                        name = f"{name}('{event_name}')"
                                        call_tag = 'event_trigger'
                                        break

                        if name == 'NotImplementedError':
                            node_map[symbol_node]['abstract'] = True

                        category, engine_tag = self.engine.categorize_call(name, self.language_name, results['imports'])
                        if not call_tag:
                            call_tag = engine_tag
                        
                        if category == 'ignore':
                            continue
                            
                        call_obj = {
                            'name': name,
                            'line': call_node.start_point[0] + 1,
                            'type': category,
                            'tag': call_tag
                        }
                        
                        if call_obj not in node_map[symbol_node]['calls']:
                            node_map[symbol_node]['calls'].append(call_obj)

        # Final assembly
        for node, data in node_map.items():
            sig_hash = self.engine.calculate_sig_hash(
                data['parent_context'], data['name'], data['params'], data['return_type']
            )
            
            # Identify role and override
            role = "symbol"
            if self.engine.is_closure(data['name'], data['parent_context'], data['parent_type']):
                role = "closure"
            
            is_override = False
            if data['type'] == 'func' and data['parent_context'] != 'global':
                p_node = node.parent
                while p_node and p_node not in node_map: p_node = p_node.parent
                if p_node and node_map[p_node]['type'] == 'class':
                    if node_map[p_node]['inheritance'] or node_map[p_node]['interfaces']:
                        is_override = True
            
            item = {
                'name': data['name'],
                'parent': data['parent_context'],
                'type': data['type'],
                'role': role,
                'params': data['params'],
                'return_type': data['return_type'],
                'docstring': data['docstring'],
                'decorators': data['decorators'],
                'inheritance': data['inheritance'],
                'interfaces': data['interfaces'],
                'calls': data['calls'],
                'abstract': data['abstract'],
                'override': is_override,
                'start_point': node.start_point,
                'end_point': node.end_point,
                'sig_hash': sig_hash
            }
            
            if data['type'] == 'func':
                results['functions'].append(item)
            else:
                results['classes'].append(item)

        return results
