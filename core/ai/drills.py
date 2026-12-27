"""Paper exercises. The reference answer is always in the original source."""
import re

import engine
import labs
import practice
import synthesis


def _mixed(lines):
    """Always the same mix for the same example, and never the right order."""
    mixed = sorted(lines,key=lambda x:synthesis._hash("mix",x))
    return mixed if mixed!=lines else lines[::-1]


_SAID = re.compile(r"""/\*.*?(?:\*/|\Z)|<!--.*?(?:-->|\Z)|\"{3}.*?(?:\"{3}|\Z)|'{3}.*?(?:'{3}|\Z)|"(?:\\.|[^"\\])*(?:"|\Z)|'(?:\\.|[^'\\])*(?:'|\Z)|`(?:\\.|[^`\\])*(?:`|\Z)|(?:\#|//|(?<=[\s;])--(?=\s)|(?m:^)[ \t]*(?:--|(?i:rem)\b))[^\n]*""",re.S)


def _runs(code,at):
    """Whether that place is code, not a comment or a text between quotes."""
    return not any(m.start()<=at<m.end() for m in _SAID.finditer(code))


def make(unit,sections,lang):
    es = lang=="es"
    def exercise(title,question,answer,refs):
        return labs.validate(dict(id="paper-"+synthesis._hash(unit["id"],question)[:16],unit=unit["id"],
            kind="exercise",origin="source",minutes=4,title=title,statement=question,solution=answer,
            sources=refs[:40],checks=[dict(id="compare",type="manual",
            label="Compara tu respuesta con el ejemplo original." if es else "Compare your answer with the original example.")]))
    found,commands = {},{}
    for s in sections:
        text,refs = s["text"],s["chunks"]
        if not refs or engine.SECRET.search(text) or engine._UNSAFE_CMD_RE.search(text):
            continue
        for _,code in synthesis.split(text)[1]:
            lines = [line for line in code.splitlines() if line.strip()]
            if not (3<=len(lines)<=8 and len(lines)==len(set(lines)) and len(code)<1200):
                continue
            # Only reorder when a later step uses a value introduced earlier.
            names = re.finditer(r"(?m)^\s*(?:(?:let|var|const) )?([a-zA-Z_]\w*)\s*=(?!=)[^\n]*",code)
            if any(_runs(code,m.start(1)) and (use:=next((u for u in re.finditer(r"\b"+m[1]+r"\b",code[m.end():]) if _runs(code,m.end()+u.start())),None))
                   and not re.match(r"\s*=(?!=)",code[m.end()+use.end():]) for m in names):
                found["order"] = exercise("Ordena los pasos" if es else "Put the steps in order",
                    ("Las líneas de este ejemplo están mezcladas. Escríbelas en su orden.\n" if es else "The lines of this example are mixed up. Write them in order.\n")+
                    "```\n"+"\n".join(_mixed(lines))+"\n```",code,refs)
            match = next((m for m in re.finditer(r"==|!=|>=|<=|(?<= )\+(?= )",code) if _runs(code,m.start())),None)
            if match:
                other = {"==":"!=","!=":"==",">=":"<=","<=":">=","+":"-"}[match[0]]
                found["change"] = exercise("Encuentra el error" if es else "Find the mistake",
                    ("Este ejemplo tiene un error en una línea y ya no hace lo que debe. Encuéntralo y corrígelo.\n" if es else "One line of this example is wrong and it no longer does its job. Find it and fix it.\n")+
                    "```\n"+code[:match.start()]+other+code[match.end():]+"\n```",code,refs)
        for row in practice.command_exercises([(s["title"],text)],lang):
            cmd,task = row["answer"],row["task"]
            commands.setdefault(cmd,(task,refs))
            flag = re.search(r"(?<!\S)--?[a-zA-Z][\w-]*",cmd)
            word = flag or re.match(r"[a-zA-Z][\w-]+",cmd)
            if word and word[0] not in task.split():
                found["gap"] = exercise("Completa el comando" if es else "Complete the command",
                    task+"\n"+cmd[:word.start()]+"____"+cmd[word.end():],cmd,refs)
        if len(commands)>=2 and len(found)>=3:
            break
    keys = list(commands)[:3]
    if len(keys)>=2 and len({commands[k][0] for k in keys})==len(keys):
        found["pairs"] = exercise("Relaciona cada comando con su función" if es else "Match each command to its purpose",
            "\n".join(keys)+"\n\n"+"\n".join(commands[k][0] for k in keys[::-1]),
            "\n".join(k+" — "+commands[k][0] for k in keys),list(dict.fromkeys(c for k in keys for c in commands[k][1])))
    return list(found.values())
