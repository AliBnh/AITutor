"""Separate claims while retaining separators inside mathematical notation."""


def split_outside_groups(working, separator, limit):
    if len(working) > 1000:
        return []
    closing = {"(": ")", "[": "]", "{": "}"}
    stack = []
    clauses = []
    start = 0
    for offset, character in enumerate(working):
        if character in closing:
            stack.append(closing[character])
        elif character in closing.values():
            if not stack or stack.pop() != character:
                return []
        elif character == separator and not stack:
            clauses.append(working[start:offset].strip())
            start = offset + 1
            if len(clauses) >= limit:
                return []
    if stack or not clauses:
        return []
    clauses.append(working[start:].strip())
    return clauses if all(clauses) else []
