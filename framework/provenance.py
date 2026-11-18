"""Read upstream revisions without mistaking a containing repo for vendored code."""
import json
from pathlib import Path
import re
import subprocess


def source_revision(repository):
    repository=Path(repository).resolve()
    if (repository/'.git').exists():
        try:
            root=subprocess.run(['git','-C',str(repository),'rev-parse','--show-toplevel'],
                                capture_output=True,text=True,check=True,timeout=10)
            if Path(root.stdout.strip()).resolve()==repository:
                result=subprocess.run(['git','-C',str(repository),'rev-parse','HEAD'],
                                      capture_output=True,text=True,check=True,timeout=10)
                revision=result.stdout.strip()
                if re.fullmatch(r'[0-9a-f]{40}',revision): return revision
        except (OSError,subprocess.SubprocessError):
            pass
    record=repository.parent/(repository.name.lower()+'-source.json')
    try:
        metadata=json.loads(record.read_text(encoding='utf-8'))
        if Path(metadata['snapshot_directory']).name!=repository.name: return None
        revision=metadata['revision']
        return revision if isinstance(revision,str) and re.fullmatch(r'[0-9a-f]{40}',revision) else None
    except (OSError,ValueError,KeyError,TypeError):
        return None
