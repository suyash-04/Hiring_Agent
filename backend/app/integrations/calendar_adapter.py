import uuid
from datetime import UTC, datetime

from icalendar import Calendar, Event, vCalAddress, vText


def build_individual_ics(
    summary: str,
    description: str,
    start_time: datetime,
    end_time: datetime,
    organizer_email: str,
    attendee_email: str,
    meeting_link: str | None = None,
) -> str:
    """
    Generate a private, standards-compliant 1-on-1 .ics calendar invite.
    Each candidate receives their own unique event & meeting room (never a shared group invite).
    """
    cal = Calendar()
    cal.add("prodid", "-//Hiring AI Platform//Interview Scheduler//EN")
    cal.add("version", "2.0")
    cal.add("method", "REQUEST")

    event = Event()
    event.add("uid", f"{uuid.uuid4()}@hiringai.dev")
    event.add("dtstamp", datetime.now(UTC))
    event.add("dtstart", start_time)
    event.add("dtend", end_time)
    event.add("summary", summary)
    full_desc = description
    if meeting_link:
        full_desc = f"{description}\n\nJoin Link: {meeting_link}"
        event.add("location", meeting_link)
    event.add("description", full_desc)

    organizer = vCalAddress(f"MAILTO:{organizer_email}")
    organizer.params["cn"] = vText("Recruiting Team")
    event.add("organizer", organizer)

    attendee = vCalAddress(f"MAILTO:{attendee_email}")
    attendee.params["ROLE"] = vText("REQ-PARTICIPANT")
    attendee.params["PARTSTAT"] = vText("NEEDS-ACTION")
    event.add("attendee", attendee, encode=False)

    cal.add_component(event)
    return cal.to_ical().decode("utf-8")
