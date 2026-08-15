import os
import re

# We will generate a sidebar
sidebar = """# Prefrontal Wiki

## Introduction
- [Home](Home)

## Architecture & Deployment
- [Architecture Overview](Architecture-Overview)
- [Build, PWA & Deployment](Build-PWA-and-Deployment)
- [State & Persistence](State-and-Persistence)
- [Proxy Server & API Keys](Proxy-Server-and-API-Keys)

## Core Deep Dives
- [Message Send Pipeline](Message-Send-Pipeline)
- [Streaming Internals](Streaming-Internals)
- [Backend Adapters](Backend-Adapters)
- [Markdown & Code Rendering](Markdown-and-Code-Rendering)

## Features
- [Settings, Presets & Personas](Settings-Presets-and-Personas)
- [Profile System](Profile-System)
- [File Attachments](File-Attachments)
- [Image Generation](Image-Generation)

## Development
- [Extending Prefrontal](Extending-Prefrontal)
"""
with open("_Sidebar.md", "w") as f:
    f.write(sidebar)

# Function to add ToC
def add_toc(filepath):
    if not filepath.endswith(".md") or filepath in ["_Sidebar.md", "_Footer.md"]:
        return
    
    with open(filepath, "r") as f:
        lines = f.readlines()
        
    has_toc = any("## Table of Contents" in line for line in lines)
    if has_toc:
        return
        
    headers = []
    for line in lines:
        if line.startswith("## ") and "Table of Contents" not in line:
            headers.append(line.strip()[3:])
            
    if not headers:
        return
        
    toc_lines = ["\n## Table of Contents\n"]
    for h in headers:
        slug = h.lower().replace(" ", "-").replace(",", "").replace("&", "").replace("`", "").replace("/", "")
        slug = re.sub(r"[^a-z0-9\-]", "", slug)
        toc_lines.append(f"- [{h}](#{slug})\n")
    toc_lines.append("\n")
    
    # Insert ToC after the first h1
    out_lines = []
    inserted = False
    for line in lines:
        out_lines.append(line)
        if line.startswith("# ") and not inserted:
            out_lines.extend(toc_lines)
            inserted = True
            
    with open(filepath, "w") as f:
        f.writelines(out_lines)

for root, _, files in os.walk("."):
    for file in files:
        if file.endswith(".md"):
            add_toc(os.path.join(root, file))

print("Organized wiki.")
