#!/usr/bin/env python3
"""
Prompt Admin CLI - Command-line interface for prompt management
"""
import os
import sys
import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from rich.tree import Tree
from rich.prompt import Prompt, Confirm
from rich import print as rprint
import yaml

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prompt_manager import PromptManager

console = Console()
manager = PromptManager()


# =========================================
# CLI GROUP
# =========================================

@click.group()
@click.version_option(version='1.0.0')
def cli():
    """
    🔧 Prompt Admin CLI
    
    Manage LLM prompts, agents, and templates from the command line.
    """
    pass


# =========================================
# AGENT COMMANDS
# =========================================

@cli.command('list')
def list_agents():
    """List all available agents."""
    agents = manager.list_agents()
    
    if not agents:
        console.print("[yellow]No agents found.[/yellow]")
        return
    
    table = Table(title="📋 Available Agents", show_header=True, header_style="bold cyan")
    table.add_column("Agent Name", style="green")
    table.add_column("Templates", style="yellow")
    table.add_column("Description", style="dim")
    
    for agent in agents:
        if "error" in agent:
            table.add_row(agent["name"], "[red]Error loading[/red]", "-")
        else:
            templates = agent.get("templates", [])
            description = agent.get("description", "-")
            table.add_row(
                agent["name"],
                ", ".join(templates) if templates else "-",
                description[:50] + "..." if len(str(description)) > 50 else str(description)
            )
    
    console.print(table)


@cli.command('show')
@click.argument('agent_name')
@click.option('--raw', is_flag=True, help='Show raw YAML content')
def show_agent(agent_name, raw):
    """Show details of a specific agent."""
    try:
        agent = manager.get_agent(agent_name)
        
        if raw:
            yaml_content = yaml.dump(agent, default_flow_style=False, allow_unicode=True, sort_keys=False)
            syntax = Syntax(yaml_content, "yaml", theme="monokai", line_numbers=True)
            console.print(Panel(syntax, title=f"🤖 Agent: {agent_name}", border_style="cyan"))
        else:
            # Create a tree view
            tree = Tree(f"[bold cyan]🤖 {agent_name}[/bold cyan]")
            
            # System prompt
            system_prompt = agent.get("system_prompt", "")
            if system_prompt:
                sp_node = tree.add("[yellow]📝 System Prompt[/yellow]")
                preview = system_prompt[:100] + "..." if len(system_prompt) > 100 else system_prompt
                sp_node.add(f"[dim]{preview}[/dim]")
            
            # Description
            if agent.get("description"):
                tree.add(f"[green]📖 Description:[/green] {agent['description']}")
            
            # Templates
            templates = agent.get("templates", {})
            if templates:
                tpl_node = tree.add("[yellow]📋 Templates[/yellow]")
                for tpl_name, tpl_data in templates.items():
                    t = tpl_node.add(f"[green]{tpl_name}[/green]")
                    if isinstance(tpl_data, dict):
                        if tpl_data.get("base"):
                            base_preview = tpl_data["base"][:50] + "..." if len(tpl_data["base"]) > 50 else tpl_data["base"]
                            t.add(f"[dim]base: {base_preview}[/dim]")
                        if tpl_data.get("llm_overrides"):
                            overrides = ", ".join(tpl_data["llm_overrides"].keys())
                            t.add(f"[cyan]overrides: {overrides}[/cyan]")
            
            # LLM Settings
            llm_settings = agent.get("llm_settings", {})
            if llm_settings:
                llm_node = tree.add("[yellow]⚙️  LLM Settings[/yellow]")
                for llm_name, settings in llm_settings.items():
                    s = llm_node.add(f"[blue]{llm_name}[/blue]")
                    for key, value in settings.items():
                        s.add(f"[dim]{key}: {value}[/dim]")
            
            console.print(tree)
            
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('create')
@click.argument('agent_name')
@click.option('--description', '-d', default='', help='Agent description')
@click.option('--from-scaffold', is_flag=True, help='Create from scaffold template')
def create_agent(agent_name, description, from_scaffold):
    """Create a new agent."""
    try:
        if from_scaffold:
            scaffold = manager.get_agent_scaffold()
            scaffold['description'] = description or scaffold.get('description', '')
        else:
            scaffold = {
                'description': description,
                'system_prompt': 'You are a helpful AI assistant.',
                'templates': {},
                'llm_settings': {
                    'claude': {'model': 'claude-sonnet-4-20250514', 'temperature': 0.7, 'max_tokens': 2048},
                    'gemini': {'model': 'gemini-2.0-flash', 'temperature': 0.7, 'max_tokens': 2048},
                    'gpt4': {'model': 'gpt-4-turbo', 'temperature': 0.7, 'max_tokens': 2048}
                }
            }
        
        agent = manager.create_agent(agent_name, scaffold)
        console.print(f"[green]✅ Agent '{agent_name}' created successfully![/green]")
        
        # Show file path
        agent_path = os.path.join(manager.agents_dir, f"{agent_name}.yaml")
        console.print(f"[dim]File: {agent_path}[/dim]")
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('delete')
@click.argument('agent_name')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
def delete_agent(agent_name, force):
    """Delete an agent."""
    try:
        if not force:
            if not Confirm.ask(f"[yellow]Are you sure you want to delete agent '{agent_name}'?[/yellow]"):
                console.print("[dim]Cancelled.[/dim]")
                return
        
        manager.delete_agent(agent_name)
        console.print(f"[green]✅ Agent '{agent_name}' deleted.[/green]")
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


# =========================================
# TEMPLATE COMMANDS
# =========================================

@cli.command('templates')
@click.argument('agent_name')
def list_templates(agent_name):
    """List templates for an agent."""
    try:
        agent = manager.get_agent(agent_name)
        templates = agent.get("templates", {})
        
        if not templates:
            console.print(f"[yellow]No templates found for agent '{agent_name}'.[/yellow]")
            return
        
        table = Table(title=f"📋 Templates for {agent_name}", show_header=True, header_style="bold cyan")
        table.add_column("Template", style="green")
        table.add_column("Has Base", style="yellow")
        table.add_column("LLM Overrides", style="blue")
        
        for tpl_name, tpl_data in templates.items():
            if isinstance(tpl_data, dict):
                has_base = "✓" if tpl_data.get("base") else "✗"
                overrides = ", ".join(tpl_data.get("llm_overrides", {}).keys()) or "-"
            else:
                has_base = "✓"
                overrides = "-"
            
            table.add_row(tpl_name, has_base, overrides)
        
        console.print(table)
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('add-template')
@click.argument('agent_name')
@click.argument('template_name')
@click.option('--base', '-b', default='', help='Base prompt template')
@click.option('--interactive', '-i', is_flag=True, help='Interactive mode for multi-line input')
def add_template(agent_name, template_name, base, interactive):
    """Add a new template to an agent."""
    try:
        if interactive:
            console.print("[cyan]Enter base template (Ctrl+D or empty line to finish):[/cyan]")
            lines = []
            try:
                while True:
                    line = input()
                    if line == "":
                        break
                    lines.append(line)
            except EOFError:
                pass
            base = "\n".join(lines)
        
        template_data = {
            'base': base or 'Enter your prompt template here with {{variable}} placeholders.',
            'llm_overrides': {}
        }
        
        manager.add_template(agent_name, template_name, template_data)
        console.print(f"[green]✅ Template '{template_name}' added to '{agent_name}'.[/green]")
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('show-template')
@click.argument('agent_name')
@click.argument('template_name')
@click.option('--llm', default=None, help='Show specific LLM override')
def show_template(agent_name, template_name, llm):
    """Show a specific template."""
    try:
        template = manager.get_template(agent_name, template_name)
        
        if llm:
            # Show specific LLM version
            if isinstance(template, dict) and llm in template.get("llm_overrides", {}):
                content = template["llm_overrides"][llm]
            elif isinstance(template, dict):
                content = template.get("base", template)
            else:
                content = template
            
            console.print(Panel(
                content,
                title=f"📝 {agent_name}/{template_name} ({llm})",
                border_style="cyan"
            ))
        else:
            # Show full template structure
            yaml_content = yaml.dump({template_name: template}, default_flow_style=False, allow_unicode=True)
            syntax = Syntax(yaml_content, "yaml", theme="monokai", line_numbers=True)
            console.print(Panel(syntax, title=f"📝 {agent_name}/{template_name}", border_style="cyan"))
            
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


# =========================================
# PREVIEW COMMAND
# =========================================

@cli.command('preview')
@click.argument('agent_name')
@click.argument('template_name')
@click.option('--llm', default='claude', help='LLM to preview for (claude, gemini, gpt4)')
@click.option('--vars', '-v', multiple=True, help='Variables in key=value format')
def preview_prompt(agent_name, template_name, llm, vars):
    """Preview a rendered prompt with variables."""
    try:
        # Parse variables
        variables = {}
        for v in vars:
            if '=' in v:
                key, value = v.split('=', 1)
                variables[key] = value
        
        prompt, system_prompt = manager.preview_prompt(agent_name, template_name, llm, variables)
        
        console.print(Panel(
            system_prompt,
            title="[cyan]System Prompt[/cyan]",
            border_style="blue"
        ))
        
        console.print(Panel(
            prompt,
            title=f"[cyan]User Prompt ({llm})[/cyan]",
            border_style="green"
        ))
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


# =========================================
# BACKUP COMMANDS
# =========================================

@cli.command('backup')
@click.option('--description', '-d', default='', help='Backup description')
def create_backup(description):
    """Create a backup of all prompts."""
    try:
        backup_id = manager.create_backup(description)
        console.print(f"[green]✅ Backup created: {backup_id}[/green]")
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('backups')
def list_backups():
    """List all backups."""
    try:
        backups = manager.list_backups()
        
        if not backups:
            console.print("[yellow]No backups found.[/yellow]")
            return
        
        table = Table(title="📦 Backups", show_header=True, header_style="bold cyan")
        table.add_column("Backup ID", style="green")
        table.add_column("Created", style="yellow")
        table.add_column("Description", style="dim")
        
        for backup in backups:
            # Parse backup ID for date info
            parts = backup.replace('.tar.gz', '').split('_')
            if len(parts) >= 2:
                date_str = parts[1]
                created = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]} {date_str[9:11]}:{date_str[11:13]}:{date_str[13:15]}"
            else:
                created = "-"
            
            table.add_row(backup.replace('.tar.gz', ''), created, "-")
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('restore')
@click.argument('backup_id')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
def restore_backup(backup_id, force):
    """Restore from a backup."""
    try:
        if not force:
            if not Confirm.ask(f"[yellow]This will overwrite current prompts. Continue?[/yellow]"):
                console.print("[dim]Cancelled.[/dim]")
                return
        
        manager.restore_backup(backup_id)
        console.print(f"[green]✅ Restored from backup: {backup_id}[/green]")
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


# =========================================
# UTILITY COMMANDS
# =========================================

@cli.command('edit')
@click.argument('agent_name')
def edit_agent(agent_name):
    """Open agent YAML in default editor."""
    try:
        agent_path = os.path.join(manager.agents_dir, f"{agent_name}.yaml")
        
        if not os.path.exists(agent_path):
            console.print(f"[red]Agent '{agent_name}' not found.[/red]")
            sys.exit(1)
        
        # Get editor from environment
        editor = os.environ.get('EDITOR', os.environ.get('VISUAL', 'nano'))
        
        console.print(f"[cyan]Opening {agent_path} in {editor}...[/cyan]")
        os.system(f'{editor} "{agent_path}"')
        
        console.print("[green]✅ Editor closed. Changes saved to file.[/green]")
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('validate')
@click.argument('agent_name')
def validate_agent(agent_name):
    """Validate an agent's YAML configuration."""
    try:
        agent_path = os.path.join(manager.agents_dir, f"{agent_name}.yaml")
        
        if not os.path.exists(agent_path):
            console.print(f"[red]Agent '{agent_name}' not found.[/red]")
            sys.exit(1)
        
        with open(agent_path, 'r') as f:
            content = f.read()
        
        is_valid, message = manager.validate_yaml(content)
        
        if is_valid:
            console.print(f"[green]✅ Agent '{agent_name}' is valid![/green]")
            
            # Check for common issues
            agent = manager.get_agent(agent_name)
            
            if not agent.get('system_prompt'):
                console.print("[yellow]⚠️  Warning: No system_prompt defined[/yellow]")
            
            if not agent.get('templates'):
                console.print("[yellow]⚠️  Warning: No templates defined[/yellow]")
            
            if not agent.get('llm_settings'):
                console.print("[yellow]⚠️  Warning: No llm_settings defined[/yellow]")
        else:
            console.print(f"[red]❌ Validation failed:[/red] {message}")
            sys.exit(1)
            
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command('scaffold')
@click.option('--type', 'scaffold_type', type=click.Choice(['agent', 'template']), default='agent')
def show_scaffold(scaffold_type):
    """Show scaffold/template for creating new agents or templates."""
    if scaffold_type == 'agent':
        scaffold = manager.get_agent_scaffold()
    else:
        scaffold = manager.get_template_scaffold()
    
    yaml_content = yaml.dump(scaffold, default_flow_style=False, allow_unicode=True, sort_keys=False)
    syntax = Syntax(yaml_content, "yaml", theme="monokai", line_numbers=True)
    console.print(Panel(syntax, title=f"📋 {scaffold_type.title()} Scaffold", border_style="cyan"))


# =========================================
# MAIN
# =========================================

if __name__ == '__main__':
    cli()
