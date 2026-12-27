"""Restored file-tool layer. No imports or credentials required for local use."""
from workspace import Workspace

def list_files(workspace: Workspace, directory="."):
    return workspace.list_files(directory)

def read_file(workspace: Workspace, path):
    return workspace.read(path)

def write_file(workspace: Workspace, path, content):
    return workspace.write_report(path, content)
