"""Sample buggy Python code for demonstration purposes."""

import os, sys
import json
from datetime import datetime

# ── Anti-pattern 1: Global mutable state ──────────────────────────────────
global_cache = []         # mutable global
USER_TIMEOUT = 30         # magic-ish constant

# ── Anti-pattern 2: God class ─────────────────────────────────────────────
class DataProcessor:
    """
    A god class that handles reading, processing, validating, saving,
    sending emails, logging — all in one place.
    """
    def __init__(self, path, db_host, db_port, email_host, email_port, log_path,
                 max_retry, batch_size, encoding, delimiter):
        self.path       = path
        self.db_host    = db_host
        self.db_port    = db_port
        self.email_host = email_host
        self.email_port = email_port
        self.log_path   = log_path
        self.max_retry  = max_retry
        self.batch_size = batch_size
        self.encoding   = encoding
        self.delimiter  = delimiter
        self.data       = []
        self.errors     = []
        self.db         = None

    def read_file(self, filepath):
        # no docstring, no error handling
        f = open(filepath)
        lines = f.readlines()
        result = ""
        for line in lines:       # string concat in loop (O(n²))
            result += line
        return result

    def validate_data(self, data, min_val, max_val, required_fields, 
                      extra_check, flag1, flag2):
        """Validate with too many params."""
        errors = []
        for i in range(len(data)):   # should use enumerate
            item = data[i]
            if item["value"] < min_val or item["value"] > max_val:
                errors.append("out of range at " + str(i))   # magic index
            # Duplicate literal check
            if item["status"] == "pending":
                print("Item is pending:", item)              # print in prod
            if item["status"] == "pending":                  # duplicate check
                item["status"] = "processing"
            if item["status"] == "pending":                  # triplicate!
                pass
        return errors

    def process(self, data):
        result = []
        for item in data:
            if item["type"] == "A":
                if item["priority"] > 5:
                    if item["active"]:
                        if item["verified"]:               # deep nesting (4+)
                            if item["score"] > 75:
                                result.append(item)
        return result

    def save_to_db(self, data):
        # SQL injection vulnerability
        query = "SELECT * FROM users WHERE id = " + str(data["id"])
        # self.db.execute(query)  # commented out, dead code follows
        return True
        print("This line is unreachable")   # dead code

    def send_email(self, to, subject, body):
        import smtplib    # import inside function
        print("Sending email to", to)
        # hardcoded credentials
        password = "admin123"
        api_key  = "sk-prod-xxxxxxxxxxxx"  # hardcoded secret!
        return True

    def calculate_statistics(self, data):
        if len(data) == 0:
            return {}
        total = 0
        for d in data:
            total = total + d["value"]
        mean = total / len(data)
        variance = 0
        for d in data:
            variance = variance + (d["value"] - mean) ** 2  # recomputes mean each time
        variance = variance / len(data)
        return {"mean": mean, "variance": variance}

    def retry_operation(self, operation, args):
        count = 0
        while True:                  # missing termination condition guard
            try:
                return operation(*args)
            except:                  # bare except
                count += 1
                if count > 3:
                    break

    def log_error(self, msg):
        global global_cache          # uses global
        global_cache.append(msg)
        print("ERROR:", msg)

    def transform(self, x): return x * 2 + 15 - 3  # magic numbers

    def _helper1(self): pass
    def _helper2(self): pass
    def _helper3(self): pass
    def _helper4(self): pass
    def _helper5(self): pass
    def _helper6(self): pass


# ── Anti-pattern 3: Mutable default argument ─────────────────────────────
def append_item(item, lst=[]):      # mutable default!
    lst.append(item)
    return lst


# ── Anti-pattern 4: Bare except + redundant return ───────────────────────
def fetch_data(url):
    try:
        import urllib.request
        return urllib.request.urlopen(url).read()
    except:                          # bare except
        pass


# ── Anti-pattern 5: Recursive without base-case guard ────────────────────
def fibonacci(n):
    # No memoization, exponential time
    if n <= 0:
        return 0
    return fibonacci(n - 1) + fibonacci(n - 2)


# ── Anti-pattern 6: unused variables ─────────────────────────────────────
def compute_totals(records):
    total   = 0
    unused1 = "placeholder"         # assigned, never used
    unused2 = []
    for r in records:
        total += r.get("amount", 0)
    return total


# ── Clean reference function (for contrast) ──────────────────────────────
def calculate_average(numbers: list[float]) -> float:
    """
    Calculate the arithmetic mean of a list of numbers.

    Args:
        numbers: Non-empty list of numeric values.

    Returns:
        Arithmetic mean of the input values.

    Raises:
        ValueError: If the input list is empty.
    """
    if not numbers:
        raise ValueError("Cannot calculate average of empty list.")
    return sum(numbers) / len(numbers)
