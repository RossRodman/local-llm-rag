"""Writes the sample PDFs in this folder: python3 samples/make.py

Three made-up documents of different kinds (a company handbook, a lease and a
product manual), so a question has to find the right file and page among them.
Every fact is invented. samples/questions.toml asks about them and says where
each answer is; the benchmark (python -m app.bench) scores the models with it.

Plain Python, no dependencies: the PDFs are written by hand, with Helvetica,
one text line per line, so their text comes back out exactly.
"""

import textwrap
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).parent

# A4 in points, with the margins and the type sizes.
WIDTH, HEIGHT = 595, 842
LEFT, TOP, BOTTOM = 64, 778, 64
BODY, HEADING, TITLE = 10.5, 13, 19
LEADING = 15
WRAP = 86  # characters per line at 10.5 pt Helvetica in 467 pt


@dataclass
class Document:
    file: str
    title: str
    subtitle: str
    # One page per item: sections of (heading, paragraphs).
    pages: list[list[tuple[str, list[str]]]]


HANDBOOK = Document(
    file="harbor-lane-employee-handbook.pdf",
    title="Harbor Lane Studio: Employee Handbook",
    subtitle="Version 4.2, January 2026. For all employees in the Lisbon and Porto offices.",
    pages=[
        [
            (
                "1. Welcome",
                [
                    "Harbor Lane Studio is a design and product studio of 48 people. This handbook "
                    "describes how we work together: our hours, time off, remote work, travel, "
                    "equipment and growth. Where it and your employment contract disagree, the "
                    "contract wins. Questions about this handbook go to People Operations at "
                    "people@harborlane.example.",
                ],
            ),
            (
                "2. Working hours",
                [
                    "A full-time week is 40 hours. Core hours are 10:00 to 16:00, Monday to "
                    "Thursday: be available for meetings then. Outside core hours, and all day on "
                    "Fridays, plan your time as you like.",
                    "The offices are open from 8:00 to 19:00, Monday to Friday. Lunch is catered "
                    "on Tuesdays and Thursdays at 12:30 in the kitchen on the first floor.",
                    "Overtime is the exception. Hours worked beyond 40 in a week, approved in "
                    "advance by your manager, are given back as time off within the next two "
                    "months, hour for hour.",
                ],
            ),
        ],
        [
            (
                "3. Vacation",
                [
                    "Every full-time employee has 25 days of paid vacation per calendar year, on "
                    "top of public holidays. After three full years at the studio you earn one "
                    "extra day for each further year of service, up to 30 days in total. "
                    "Part-time employees have the same entitlement in proportion to their hours.",
                    "Book vacation in the time-off tool at least two weeks ahead for up to five "
                    "days, and at least six weeks ahead for longer. The studio closes between "
                    "Christmas and New Year; those days do not count against your vacation.",
                    "Unused vacation: up to 5 days can be carried over to the next year, and "
                    "must be taken by March 31. Any other unused days expire on December 31.",
                ],
            ),
            (
                "4. Sick leave",
                [
                    "Tell your manager before 10:00 on the first day you are ill. You have 10 "
                    "days of fully paid sick leave per year. A doctor's note is needed from the "
                    "fourth consecutive day of absence. Beyond 10 days, the national sickness "
                    "benefit applies and the studio tops it up to full pay for another 20 days.",
                ],
            ),
            (
                "5. Parental leave",
                [
                    "Parents of a newborn or newly adopted child have 16 weeks of leave at full "
                    "pay, regardless of gender, to take within the child's first year, in up to "
                    "three blocks. Tell People Operations at least eight weeks before the start.",
                ],
            ),
        ],
        [
            (
                "6. Remote work",
                [
                    "You can work from home up to 3 days per week. Agree the days with your team; "
                    "Tuesdays are office days for everyone.",
                    "Working from abroad is allowed for up to 4 weeks per calendar year, with "
                    "your manager's written approval and from a country where the studio may "
                    "employ you (People Operations keeps the list). Work in your usual time "
                    "zone's core hours, give or take two hours.",
                ],
            ),
            (
                "7. Home office allowance",
                [
                    "When you join, you receive a one-off home office allowance of EUR 600 for a "
                    "desk, a chair, a monitor or anything else that makes working from home "
                    "comfortable; keep the receipts. Internet at home is paid at EUR 30 per "
                    "month, with your salary. The studio's laptop, headset and second monitor "
                    "are not part of the allowance: IT provides them.",
                ],
            ),
        ],
        [
            (
                "8. Business travel",
                [
                    "Business trips need your manager's approval before you book. Book through "
                    "the travel desk at travel@harborlane.example, which pays directly.",
                    "Flights: economy class for flights under 6 hours, premium economy for "
                    "longer ones. Trains are preferred for trips under 4 hours.",
                    "Hotels: up to EUR 180 per night, or EUR 240 per night in London, Paris, "
                    "New York and Zurich. Breakfast may be included.",
                    "Meals: a daily allowance of EUR 45 in Portugal and EUR 60 abroad, with no "
                    "receipts needed. Alcohol is not reimbursed.",
                ],
            ),
            (
                "9. Expenses",
                [
                    "Submit expenses in the expenses tool within 30 days of the purchase, with a "
                    "photo of the receipt. Approved expenses are paid with the next salary. "
                    "Any single purchase over EUR 500 needs a director's approval before it is "
                    "made, not after.",
                ],
            ),
        ],
        [
            (
                "10. Equipment",
                [
                    "You receive a laptop, a headset and a second monitor on your first day. "
                    "Laptops are replaced every 3 years, or sooner when they fail. Personal "
                    "software needs IT's approval; the studio's licences cover the design tools.",
                ],
            ),
            (
                "11. Security",
                [
                    "Use the password manager for every work account. Passwords are at least 14 "
                    "characters, and two-factor authentication is required everywhere it is "
                    "offered.",
                    "A lost or stolen laptop or phone must be reported to IT within 24 hours, at "
                    "it@harborlane.example or +351 21 000 0101, so that it can be locked and "
                    "wiped remotely. You will not be blamed for reporting it.",
                    "Client files stay in the studio's shared drives. Never send them through a "
                    "personal account or a USB stick.",
                ],
            ),
            (
                "12. Learning and reviews",
                [
                    "Each employee has a learning budget of EUR 1,200 per year, and 3 learning "
                    "days, for courses, conferences or books. Performance reviews happen twice a "
                    "year, in March and September; salaries are reviewed in March.",
                ],
            ),
        ],
    ],
)

LEASE = Document(
    file="lease-14b-alder-street.pdf",
    title="Residential Lease Agreement",
    subtitle="Apartment 14B, 220 Alder Street, Riverton. Between Alder Street Homes LLC "
    "(the Landlord) and Jamie Ortega (the Tenant).",
    pages=[
        [
            (
                "1. Premises",
                [
                    "The Landlord leases to the Tenant apartment 14B at 220 Alder Street, "
                    "Riverton: a two-bedroom apartment on the fourth floor, with a kitchen, one "
                    "bathroom, a balcony and a storage locker in the basement (locker 14). The "
                    "apartment is leased unfurnished, with the kitchen appliances listed in "
                    "Annex A.",
                ],
            ),
            (
                "2. Term",
                [
                    "The lease starts on March 1, 2026 and ends on February 28, 2027 (12 "
                    "months). Unless either party ends it as described in section 11, it then "
                    "continues from month to month on the same terms.",
                ],
            ),
            (
                "3. Rent",
                [
                    "The rent is $1,850 per month, due on the first day of each month, paid by "
                    "bank transfer to the account in Annex B. The first month's rent is due when "
                    "this lease is signed.",
                    "Rent received after the 5th day of the month carries a late fee of $75. A "
                    "returned payment carries a fee of $35, on top of any late fee.",
                    "The Landlord may raise the rent only when the lease renews, with at least "
                    "90 days' written notice, and by no more than 5% per year.",
                ],
            ),
        ],
        [
            (
                "4. Security deposit",
                [
                    "The Tenant pays a security deposit of $2,775 (one and a half months' rent) "
                    "when signing. It is held in a separate, interest-bearing account.",
                    "The deposit, with its interest, is returned within 21 days after the "
                    "Tenant moves out and hands back all keys, less the cost of any damage "
                    "beyond normal wear and tear and any unpaid rent. The Landlord lists each "
                    "deduction in writing, with receipts.",
                ],
            ),
            (
                "5. Utilities",
                [
                    "The Tenant pays for electricity, gas for cooking, internet and any "
                    "streaming or phone services, and puts them in the Tenant's own name. The "
                    "Landlord pays for water, sewage, trash collection and the building's "
                    "central heating.",
                ],
            ),
            (
                "6. Use of the apartment",
                [
                    "The apartment is a private home for the Tenant and the Tenant's household, "
                    "no more than four people in total. Guests may stay up to 14 nights in a "
                    "row. Running a business that brings customers to the building is not "
                    "allowed.",
                ],
            ),
        ],
        [
            (
                "7. Pets",
                [
                    "With the Landlord's written consent, the Tenant may keep one cat, or one "
                    "dog that weighs under 25 lb (11 kg) when fully grown. A pet deposit of $400 "
                    "is then paid, returned like the security deposit. Other animals, except "
                    "fish in a tank under 20 gallons, are not allowed.",
                ],
            ),
            (
                "8. House rules",
                [
                    "Smoking and vaping are not allowed in the apartment, on the balcony or "
                    "anywhere in the building. Quiet hours are from 10 pm to 7 am. Bicycles are "
                    "kept in the bicycle room, not in the hallways.",
                    "The Tenant may hang pictures and paint the walls in light colours, and "
                    "returns them to white when moving out. Changing the locks needs the "
                    "Landlord's consent and a copy of the new key.",
                ],
            ),
            (
                "9. Subletting",
                [
                    "The Tenant may not sublet the apartment, or rent it for short stays, "
                    "without the Landlord's written consent.",
                ],
            ),
        ],
        [
            (
                "10. Repairs and entry",
                [
                    "The Tenant reports any damage or defect within 48 hours, in writing to "
                    "repairs@alderstreethomes.example. Emergencies such as a leak, no heating "
                    "in winter or a gas smell go to the 24-hour line, (555) 014-2200. The "
                    "Landlord repairs what is not caused by the Tenant within a reasonable "
                    "time, and urgent repairs within 24 hours.",
                    "The Landlord may enter the apartment for repairs, inspections or viewings "
                    "with at least 24 hours' notice, between 9 am and 6 pm, and at any time in "
                    "an emergency.",
                ],
            ),
            (
                "11. Ending the lease",
                [
                    "Either party ends the lease at the end of the term, or later during a "
                    "month-to-month renewal, with at least 60 days' written notice.",
                    "The Tenant may end it early, before February 28, 2027, with 60 days' "
                    "notice and an early termination fee of two months' rent ($3,700). The fee "
                    "is waived when a new tenant approved by the Landlord takes over the lease.",
                ],
            ),
            (
                "12. Signatures",
                [
                    "Signed in Riverton on February 10, 2026. Alder Street Homes LLC, by Dana "
                    "Whitfield, Property Manager. Jamie Ortega, Tenant.",
                ],
            ),
        ],
    ],
)

KETTLE = Document(
    file="brewline-k2-kettle-manual.pdf",
    title="Brewline K2 Variable Temperature Kettle",
    subtitle="User manual. Model BK-2200. Read it before first use and keep it.",
    pages=[
        [
            (
                "Safety",
                [
                    "Use the kettle only with its own base, on a dry, flat surface, away from "
                    "the edge of the counter. Never immerse the kettle or the base in water. Do "
                    "not open the lid while the water boils. Keep the kettle and its cord out of "
                    "the reach of children under 8.",
                ],
            ),
            (
                "Specifications",
                [
                    "Capacity: 1.7 litres (7 cups). Power: 2200 W, 220-240 V, 50/60 Hz. Body: "
                    "brushed stainless steel with a BPA-free water window. Cord storage in the "
                    "base; the cord is 75 cm long. Weight: 1.3 kg.",
                    "Temperature presets: 40, 60, 70, 80, 90 and 100 degrees Celsius. Keep warm: "
                    "holds the chosen temperature for 30 minutes. Boils 1 litre in about 3 "
                    "minutes 40 seconds.",
                ],
            ),
            (
                "In the box",
                [
                    "The kettle, the base with its cord, a removable limescale filter in the "
                    "spout, and this manual.",
                ],
            ),
        ],
        [
            (
                "Before first use",
                [
                    "Fill the kettle to MAX, boil, and pour the water away. Do this twice to "
                    "rinse the kettle.",
                ],
            ),
            (
                "Boiling and heating water",
                [
                    "Fill the kettle between the MIN mark (0.5 litres) and the MAX mark (1.7 "
                    "litres), close the lid and set it on the base. Press the temperature button "
                    "until the light for the temperature you want is on, then press Start. The "
                    "kettle beeps three times when the water is ready.",
                    "Suggested temperatures: 70 for green tea, 80 for white and oolong tea, 90 "
                    "for coffee in a pour-over, 100 for black and herbal tea. 40 is for baby "
                    "formula; always check the temperature before feeding.",
                ],
            ),
            (
                "Keep warm",
                [
                    "Press Keep Warm before or after heating: the kettle holds the temperature "
                    "for 30 minutes, then switches off. Lifting the kettle off the base pauses "
                    "it; put it back within 2 minutes to continue.",
                ],
            ),
        ],
        [
            (
                "Cleaning and descaling",
                [
                    "Wipe the outside with a damp cloth. Rinse the filter under the tap every "
                    "week.",
                    "Descale the kettle every 4 weeks in hard water areas, or every 3 months "
                    "with soft water, or sooner when white deposits build up. Dissolve 2 "
                    "tablespoons of citric acid in 1 litre of water, bring it to the boil, "
                    "leave it for 15 minutes, pour it away and rinse the kettle twice with clean "
                    "water. White vinegar works too: half vinegar, half water.",
                ],
            ),
            (
                "Error codes",
                [
                    "E1: the kettle is empty or holds too little water. It switched itself off "
                    "to protect the element (dry boil protection). Let it cool for 10 minutes, "
                    "fill it above MIN and start again.",
                    "E2: the temperature sensor is faulty. Unplug the base for 1 minute; if the "
                    "code comes back, contact support.",
                    "E3: the kettle overheated. Unplug it and let it cool for 15 minutes. If "
                    "this happens often, descale it.",
                ],
            ),
        ],
        [
            (
                "Warranty",
                [
                    "The Brewline K2 has a 2-year warranty from the date of purchase, covering "
                    "defects in materials and workmanship. Register the kettle within 30 days "
                    "of purchase at brewline.example/register to extend it by 1 year, to 3 "
                    "years in total.",
                    "The warranty does not cover damage from limescale, from dropping the "
                    "kettle, from using another base, or from commercial use. Keep the receipt: "
                    "it is the proof of the purchase date.",
                ],
            ),
            (
                "Support",
                [
                    "support@brewline.example, or +1 (555) 013-4400, Monday to Friday, 9:00 to "
                    "17:00. Have the model number (BK-2200, under the base) and the date of "
                    "purchase ready.",
                ],
            ),
            (
                "Disposal",
                [
                    "Do not throw the kettle away with household waste. Take it to a collection "
                    "point for electrical appliances.",
                ],
            ),
        ],
    ],
)

DOCUMENTS = [HANDBOOK, LEASE, KETTLE]


class Page:
    """Lines of text placed top to bottom, each in a font and size."""

    def __init__(self) -> None:
        self.y = TOP
        self.commands: list[str] = []

    def line(self, text: str, *, font: str = "F1", size: float = BODY, x: float = LEFT) -> None:
        self.commands.append(f"BT /{font} {size} Tf {x} {self.y:.1f} Td ({_escape(text)}) Tj ET")

    def gap(self, points: float) -> None:
        self.y -= points

    def room(self, lines: int) -> bool:
        return self.y - lines * LEADING > BOTTOM + 20


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def layout(document: Document) -> list[Page]:
    pages: list[Page] = []
    for number, sections in enumerate(document.pages, start=1):
        page = Page()
        if number == 1:
            page.line(document.title, font="F2", size=TITLE)
            page.gap(22)
            for line in textwrap.wrap(document.subtitle, WRAP, break_on_hyphens=False):
                page.line(line, size=BODY)
                page.gap(LEADING)
            page.gap(18)
        for heading, paragraphs in sections:
            page.line(heading, font="F2", size=HEADING)
            page.gap(LEADING + 4)
            for paragraph in paragraphs:
                lines = textwrap.wrap(paragraph, WRAP, break_on_hyphens=False)
                if not page.room(len(lines)):
                    raise SystemExit(f"{document.file}, page {number} is too long: {heading}")
                for line in lines:
                    page.line(line)
                    page.gap(LEADING)
                page.gap(6)
            page.gap(10)
        page.y = BOTTOM - 24
        page.line(f"{document.title}  |  Page {number} of {len(document.pages)}", size=8.5)
        pages.append(page)
    return pages


def pdf(document: Document) -> bytes:
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog = add(b"")  # filled in once the page tree exists
    tree = add(b"")
    regular = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    kids: list[int] = []
    for page in layout(document):
        stream = "\n".join(page.commands).encode("latin-1")
        content = add(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        kids.append(
            add(
                b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d]"
                b" /Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> /Contents %d 0 R >>"
                % (tree, WIDTH, HEIGHT, regular, bold, content)
            )
        )

    objects[catalog - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % tree
    objects[tree - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % kid for kid in kids),
        len(kids),
    )
    info = add(
        b"<< /Title (%s) /Producer (local-llm-rag samples/make.py) >>"
        % _escape(document.title).encode("latin-1")
    )

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        catalog,
        info,
        xref,
    )
    return bytes(out)


if __name__ == "__main__":
    for document in DOCUMENTS:
        path = HERE / document.file
        path.write_bytes(pdf(document))
        print(f"{path.relative_to(HERE.parent)}: {len(document.pages)} pages")
