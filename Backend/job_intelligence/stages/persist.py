"""Persistence stage helpers for writing extracted JD fields."""


def apply_job_description(job, fields: dict) -> None:
    """Apply parsed page fields to the scraper-created job record."""
    job.title = fields["title"]
    job.company = fields["company"]
    job.description = fields["description"]
    job.location = fields["location"] or job.location
    job.salary = fields["salary"] or job.salary
    job.experience = fields["experience"] or job.experience
