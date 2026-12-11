"""Job alert for tech jobs in Bangladesh.

Searches Bdjobs, LinkedIn, skill.jobs, NextJobz, company careers pages and remote job boards for the
roles in your profile, keeps every posting it has seen in SQLite, and tells you (desktop toast,
Telegram, email) only about the ones it hasn't seen before.

    py -m jobalert          # check now
    py -m jobalert ui       # the web app
"""

__version__ = "2.0.0"
