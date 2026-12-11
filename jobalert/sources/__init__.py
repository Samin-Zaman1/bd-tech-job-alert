"""Where jobs come from. Every fetcher yields job dicts with: id, source, title, company, location, url,
posted, deadline, salary, experience, and optionally region ("bd" or "global"), work_mode ("remote",
"hybrid", "onsite"), text (the description: used for fit, never stored) and, for remote jobs,
eligibility (who may apply) and open_to_bd."""
