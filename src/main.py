import os
import argparse
import json
from extractor import CodeExtractor
from skeletonizer import Skeletonizer

def get_tokens(text):
    # Simple whitespace based token count as a fallback if tiktoken not available
    # For POC phase 1, we can just use this or char count
    return len(text.split())

def process_repo(input_path, output_path=None, mode='info'):
    extractors = {
        'python': CodeExtractor('python'),
        'typescript': CodeExtractor('typescript'),
        'tsx': CodeExtractor('tsx')
    }
    sk = Skeletonizer()
    
    report = {
        'files': [],
        'total_original_chars': 0,
        'total_skeleton_chars': 0
    }

    for root, dirs, files in os.walk(input_path):
        for file in files:
            ext = os.path.splitext(file)[1]
            if ext not in ['.py', '.ts', '.tsx']:
                continue
                
            file_path = os.path.join(root, file)
            rel_path = os.path.relpath(file_path, input_path)
            
            with open(file_path, 'rb') as f:
                content_bytes = f.read()
                content_str = content_bytes.decode('utf8', errors='ignore')
            
            file_data = {
                'path': rel_path,
                'original_size': len(content_str),
            }

            # 1. Extraction
            if mode in ['info', 'both']:
                results = extractors[sk.get_language(file_path)].extract(content_bytes)
                file_data['extracted'] = results
                print(f"Parsed {rel_path}: {len(results['functions'])} funcs, {len(results['classes'])} classes")

            # 2. Skeletonization
            if mode in ['skeleton', 'both']:
                skeleton_str = sk.skeletonize(file_path)
                file_data['skeleton_size'] = len(skeleton_str)
                
                if output_path:
                    target_path = os.path.join(output_path, rel_path)
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    with open(target_path, 'w', encoding='utf-8') as f:
                        f.write(skeleton_str)
            
            report['files'].append(file_data)
            report['total_original_chars'] += file_data['original_size']
            if 'skeleton_size' in file_data:
                report['total_skeleton_chars'] += file_data['skeleton_size']

    # Final Summary
    print("\n" + "="*30)
    print("POC Step 1 Execution Summary")
    print("="*30)
    print(f"Total Files Processed: {len(report['files'])}")
    print(f"Total Original Chars: {report['total_original_chars']}")
    if report['total_skeleton_chars'] > 0:
        reduction = (1 - report['total_skeleton_chars'] / report['total_original_chars']) * 100
        print(f"Total Skeleton Chars: {report['total_skeleton_chars']}")
        print(f"Compression Ratio (Chars): {reduction:.2f}%")
    print("="*30)
    
    return report

def main():
    parser = argparse.ArgumentParser(description="Repo-knowledge-agent Integrated Tool")
    parser.add_argument("path", help="File or directory to process", nargs="?")
    parser.add_argument("--mode", choices=['info', 'skeleton', 'both'], default='both', help="Operation mode")
    parser.add_argument("--output", help="Output directory for skeleton files")
    parser.add_argument("--save-report", help="Path to save JSON report")
    args = parser.parse_args()

    input_path = args.path
    if input_path and input_path.startswith("path="):
        input_path = input_path.split("=", 1)[1]
    
    if not input_path:
        parser.print_help()
        return

    if not os.path.exists(input_path):
        print(f"Error: Path '{input_path}' not found.")
        return

    report = process_repo(input_path, args.output, args.mode)
    
    if args.save_report:
        with open(args.save_report, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print(f"Report saved to {args.save_report}")

if __name__ == "__main__":
    main()
