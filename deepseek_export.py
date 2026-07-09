#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import re
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any


class DeepSeekExporter:
    def __init__(self, input_dir: str, output_dir: str):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def find_html_files(self) -> List[Path]:
        html_files = list(self.input_dir.glob("*.html"))
        json_files = list(self.input_dir.glob("*.json"))
        return sorted(html_files + json_files)

    def parse_html_file(self, file_path: Path) -> List[Dict[str, Any]]:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            conversations = []
            
            chat_pattern = r'<div[^>]*class=["\']chat-content["\'][^>]*>(.*?)</div>'
            matches = re.findall(chat_pattern, content, re.DOTALL)
            
            for match in matches:
                messages = []
                
                user_pattern = r'<div[^>]*class=["\']user-message["\'][^>]*>(.*?)</div>'
                assistant_pattern = r'<div[^>]*class=["\']assistant-message["\'][^>]*>(.*?)</div>'
                
                user_matches = re.findall(user_pattern, match, re.DOTALL)
                assistant_matches = re.findall(assistant_pattern, match, re.DOTALL)
                
                max_len = max(len(user_matches), len(assistant_matches))
                for i in range(max_len):
                    if i < len(user_matches):
                        user_text = self.clean_html_text(user_matches[i])
                        if user_text.strip():
                            messages.append({"role": "user", "content": user_text.strip()})
                    
                    if i < len(assistant_matches):
                        assistant_text = self.clean_html_text(assistant_matches[i])
                        if assistant_text.strip():
                            messages.append({"role": "assistant", "content": assistant_text.strip()})
                
                if messages:
                    conversations.append({"messages": messages})
            
            if not conversations:
                conversations = self.extract_from_script_tags(content)
            
            return conversations
        
        except Exception as e:
            print(f"Error parsing HTML file {file_path}: {e}")
            return []

    def extract_from_script_tags(self, content: str) -> List[Dict[str, Any]]:
        try:
            script_pattern = r'<script[^>]*>(.*?)</script>'
            scripts = re.findall(script_pattern, content, re.DOTALL)
            
            for script in scripts:
                data_pattern = r'(?:window\.__INITIAL_STATE__|window\.initialData|var\s+chatData)\s*=\s*({.*?});'
                match = re.search(data_pattern, script, re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1))
                        return self.parse_json_data(data)
                    except json.JSONDecodeError:
                        pass
                
                json_pattern = r'\[\s*\{.*?"role":\s*["\'](?:user|assistant)["\'].*?\}\s*\]'
                match = re.search(json_pattern, script, re.DOTALL)
                if match:
                    try:
                        messages = json.loads(match.group(0))
                        if messages:
                            return [{"messages": messages}]
                    except json.JSONDecodeError:
                        pass
            
            return []
        except Exception:
            return []

    def parse_json_file(self, file_path: Path) -> List[Dict[str, Any]]:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return self.parse_json_data(data)
        except Exception as e:
            print(f"Error parsing JSON file {file_path}: {e}")
            return []

    def parse_json_data(self, data: Any) -> List[Dict[str, Any]]:
        conversations = []
        
        try:
            if isinstance(data, dict):
                for key in ['conversations', 'chatHistory', 'history', 'messages']:
                    if key in data:
                        val = data[key]
                        if isinstance(val, list):
                            if val and isinstance(val[0], dict) and 'role' in val[0]:
                                conversations.append({"messages": val})
                            else:
                                for item in val:
                                    if isinstance(item, dict) and 'messages' in item:
                                        conversations.append(item)
            
            if isinstance(data, list):
                if data and isinstance(data[0], dict) and 'role' in data[0]:
                    conversations.append({"messages": data})
                else:
                    for item in data:
                        if isinstance(item, dict):
                            if 'messages' in item:
                                conversations.append(item)
                            elif 'role' in item:
                                conversations.append({"messages": [item]})
        
        except Exception as e:
            print(f"Error parsing JSON data: {e}")
        
        return conversations

    def clean_html_text(self, html: str) -> str:
        html = re.sub(r'<[^>]+>', '', html)
        html = re.sub(r'&nbsp;', ' ', html)
        html = re.sub(r'&amp;', '&', html)
        html = re.sub(r'&lt;', '<', html)
        html = re.sub(r'&gt;', '>', html)
        html = re.sub(r'\s+', ' ', html)
        return html.strip()

    def generate_md_content(self, conversation: Dict[str, Any], index: int) -> str:
        messages = conversation.get('messages', [])
        if not messages:
            return ""
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        first_user_msg = ""
        for msg in messages:
            if msg.get('role') == 'user':
                first_user_msg = msg.get('content', "")[:50]
                break
        
        md_lines = []
        md_lines.append(f"# DeepSeek 对话记录 #{index}")
        md_lines.append(f"")
        md_lines.append(f"> **创建时间**: {timestamp}")
        md_lines.append(f"> **对话主题**: {first_user_msg}..." if first_user_msg else "")
        md_lines.append(f"")
        md_lines.append("---")
        md_lines.append(f"")
        
        for msg in messages:
            role = msg.get('role', '')
            content = msg.get('content', '')
            
            if role == 'user':
                md_lines.append(f"## 🧑 你的问题")
                md_lines.append(f"")
                md_lines.append(content)
                md_lines.append(f"")
            elif role == 'assistant':
                md_lines.append(f"## 🤖 DeepSeek 的回答")
                md_lines.append(f"")
                md_lines.append(content)
                md_lines.append(f"")
            else:
                md_lines.append(f"## {role}")
                md_lines.append(f"")
                md_lines.append(content)
                md_lines.append(f"")
            
            md_lines.append("---")
            md_lines.append(f"")
        
        return '\n'.join(md_lines)

    def export_all(self) -> int:
        files = self.find_html_files()
        if not files:
            print("未找到任何 HTML 或 JSON 文件")
            return 0
        
        total_conversations = 0
        
        for file_path in files:
            print(f"正在处理文件: {file_path.name}")
            
            if file_path.suffix.lower() == '.html':
                conversations = self.parse_html_file(file_path)
            else:
                conversations = self.parse_json_file(file_path)
            
            for i, conversation in enumerate(conversations, 1):
                md_content = self.generate_md_content(conversation, total_conversations + i)
                if md_content:
                    filename = f"对话_{total_conversations + i:03d}.md"
                    output_path = self.output_dir / filename
                    with open(output_path, 'w', encoding='utf-8') as f:
                        f.write(md_content)
                    print(f"  -> 已导出: {filename}")
            
            total_conversations += len(conversations)
        
        print(f"\n导出完成！共导出 {total_conversations} 个对话")
        return total_conversations


def main():
    parser = argparse.ArgumentParser(description='DeepSeek 网页版历史对话导出工具')
    parser.add_argument('--input', '-i', default='./downloads', 
                        help='浏览器下载的文件所在目录 (默认: ./downloads)')
    parser.add_argument('--output', '-o', default='./exports', 
                        help='导出的 MD 文件保存目录 (默认: ./exports)')
    args = parser.parse_args()
    
    exporter = DeepSeekExporter(args.input, args.output)
    exporter.export_all()


if __name__ == '__main__':
    main()