import os
from extractor import CodeExtractor

class Skeletonizer:
    def __init__(self):
        self.extractors = {
            'python': CodeExtractor('python'),
            'typescript': CodeExtractor('typescript'),
            'tsx': CodeExtractor('tsx')
        }

    def get_language(self, file_path):
        ext = os.path.splitext(file_path)[1]
        if ext == '.py': return 'python'
        if ext == '.ts': return 'typescript'
        if ext == '.tsx': return 'tsx'
        return None

    def skeletonize(self, file_path):
        lang = self.get_language(file_path)
        if not lang:
            return None

        with open(file_path, 'rb') as f:
            code_bytes = f.read()

        # Re-fetch nodes to get byte offsets
        tree = self.extractors[lang].parser.parse(code_bytes)
        
        replacements = []
        
        def collect_bodies(node):
            # Only hollow out functions/methods, not classes
            if node.type in ['function_definition', 'function_declaration', 'method_definition']:
                body_node = None
                doc_node = None
                for child in node.children:
                    if child.type in ['block', 'statement_block']:
                        body_node = child
                        if lang == 'python' and body_node.type == 'block':
                            if len(body_node.children) > 0:
                                first = body_node.children[0]
                                if first.type == 'expression_statement':
                                    for sub in first.children:
                                        if sub.type == 'string':
                                            doc_node = first
                                            break
                        break
                
                if body_node:
                    start_byte = body_node.start_byte
                    end_byte = body_node.end_byte
                    
                    placeholder = "..." if lang == 'python' else "{ /* implementation hidden */ }"
                    
                    if doc_node:
                        # Keep the docstring, replace everything AFTER it until the end of the body
                        # We want to keep the indentation if possible
                        start_byte = doc_node.end_byte
                        replacements.append((start_byte, end_byte, f"\n    {placeholder}"))
                    else:
                        if lang in ['typescript', 'tsx']:
                            # Keep brackets for TS
                            replacements.append((start_byte + 1, end_byte - 1, f" /* implementation hidden */ "))
                        else:
                            # In Python, we need to keep the colon if it's not part of the block
                            # Actually the colon is NOT part of the block.
                            # The block starts after the colon.
                            replacements.append((start_byte, end_byte, f"\n    {placeholder}"))
                    
                    # Do not recurse into function bodies
                    return

            for child in node.children:
                collect_bodies(child)

        collect_bodies(tree.root_node)
        
        # Sort replacements by start_byte descending to apply from bottom up
        replacements.sort(key=lambda x: x[0], reverse=True)
        
        skeleton = bytearray(code_bytes)
        for start, end, text in replacements:
            skeleton[start:end] = text.encode('utf8')
            
        return skeleton.decode('utf8')

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        sk = Skeletonizer()
        print(sk.skeletonize(sys.argv[1]))
    else:
        # Self test
        test_py = "test_skeleton.py"
        with open(test_py, "w") as f:
            f.write("import os\n\ndef complex_function(a, b):\n    \"\"\"Doc\"\"\"\n    return a+b\n\nclass MyClass:\n    def method(self):\n        pass\n")
        sk = Skeletonizer()
        print("Python Skeleton:")
        print(sk.skeletonize(test_py))
        os.remove(test_py)

        test_ts = "test_skeleton.ts"
        with open(test_ts, "w") as f:
            f.write("import { x } from 'y';\n\nfunction test(a: number) {\n  console.log(a);\n  return a * 2;\n}\n\nclass User {\n  getName() {\n    return 'name';\n  }\n}")
        print("\nTypeScript Skeleton:")
        print(sk.skeletonize(test_ts))
        os.remove(test_ts)
