import click
from email_validator import EmailNotValidError, validate_email
from flask import current_app

from .extensions import db
from .models import Lead, User, utcnow


def _normalise_email(value):
    try:
        return validate_email(value, check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise click.BadParameter(str(exc)) from None


def _check_password(value):
    if len(value) < 12:
        raise click.BadParameter("Use at least 12 characters.")
    return value


def register_cli(app):
    @app.cli.command("create-admin")
    @click.option("--email", prompt=True, envvar="NOVA_ADMIN_EMAIL", help="Admin email address.")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True,
                  envvar="NOVA_ADMIN_PASSWORD", help="At least 12 characters.")
    def create_admin(email, password):
        """Create the first admin account. There is no default password."""
        email = _normalise_email(email)
        _check_password(password)
        if db.session.scalar(db.select(User).filter_by(email=email)):
            raise click.ClickException("An account with that email already exists. Use reset-password instead.")
        user = User(email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Admin account created for {email}.")

    @app.cli.command("reset-password")
    @click.option("--email", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def reset_password(email, password):
        """Set a new password for an existing admin."""
        user = db.session.scalar(db.select(User).filter_by(email=_normalise_email(email)))
        if not user:
            raise click.ClickException("No account with that email.")
        user.set_password(_check_password(password))
        db.session.commit()
        click.echo("Password updated.")

    @app.cli.command("seed-demo")
    @click.option("--force", is_flag=True, help="Add demo content even if content already exists.")
    def seed_demo_cmd(force):
        """Add labelled demonstration content (concept projects, sample services, FAQ)."""
        from .seed import seed_demo
        created = seed_demo(force=force)
        click.echo("Demo content added." if created else "Content already exists. Use --force to add demo content anyway.")

    @app.cli.command("purge-leads")
    @click.option("--days", type=int, default=None, help="Delete leads older than this. Defaults to the setting.")
    @click.option("--dry-run", is_flag=True)
    def purge_leads(days, dry_run):
        """Delete leads older than the retention period."""
        from datetime import timedelta

        from .services.settings import get_settings
        if days is None:
            days = int(get_settings().get("lead_retention_days") or 365)
        cutoff = utcnow() - timedelta(days=days)
        query = db.select(Lead).where(Lead.created_at < cutoff)
        old = db.session.scalars(query).all()
        if not dry_run:
            for lead in old:
                db.session.delete(lead)
            db.session.commit()
        verb = "Would delete" if dry_run else "Deleted"
        click.echo(f"{verb} {len(old)} lead(s) older than {days} days.")
        current_app.logger.info("purge-leads removed %s records", len(old) if not dry_run else 0)
