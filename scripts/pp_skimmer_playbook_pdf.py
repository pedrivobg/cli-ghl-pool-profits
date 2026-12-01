"""Skimmer + CRM playbook for the Pool Profits team (Frank, Ed): everything the native integration can do, for the next
clients. English, first person as Pedro. Facts from the Pool Keepers build (Nov 2026), checked live.

    python3 scripts/pp_skimmer_playbook_pdf.py reports/skimmer/Skimmer-CRM-Integration-Playbook.pdf
"""
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

OUT = sys.argv[1]
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)

NAVY = colors.HexColor("#0B3954")
TEAL = colors.HexColor("#087E8B")
SOFT = colors.HexColor("#EAF4F5")
LINE = colors.HexColor("#C9DADC")
WARN = colors.HexColor("#FFF4E0")
GOOD = colors.HexColor("#E8F5E9")
INK = colors.HexColor("#1F2A30")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=NAVY,
                    alignment=TA_LEFT, spaceAfter=4)
SUB = ParagraphStyle("SUB", parent=ss["Normal"], fontName="Helvetica", fontSize=10, textColor=TEAL, spaceAfter=12)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=13.5, leading=17, textColor=NAVY,
                    spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=TEAL,
                    spaceBefore=8, spaceAfter=4)
B = ParagraphStyle("B", parent=ss["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=INK, spaceAfter=6)
SM = ParagraphStyle("SM", parent=B, fontSize=8.8, leading=11.6, spaceAfter=0)
TH = ParagraphStyle("TH", parent=SM, fontName="Helvetica-Bold", textColor=colors.white)
W = 7.0 * inch


def p(t, s=B):
    return Paragraph(t, s)


def bullets(items, style=B):
    return ListFlowable([ListItem(p(i, style), leftIndent=12, value="•") for i in items], bulletType="bullet",
                        start="•", leftIndent=14, bulletFontSize=9)


def table(rows, widths, head=True):
    data = [[p(c, TH if (head and r == 0) else SM) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    for r in range(1 if head else 0, len(rows)):
        if r % 2 == 0:
            st.append(("BACKGROUND", (0, r), (-1, r), SOFT))
    t.setStyle(TableStyle(st))
    return t


def callout(text, bg=WARN):
    t = Table([[p(text, SM)]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def footer(c, d):
    c.saveState()
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6B7B82"))
    c.drawString(0.75 * inch, 0.5 * inch, "Pool Profits · internal · Skimmer + CRM integration playbook · Pedro · Dec 1, 2026")
    c.drawRightString(7.75 * inch, 0.5 * inch, f"Page {d.page}")
    c.restoreState()


s = [p("Skimmer + CRM: integration playbook", H1),
     p("Everything the Skimmer connection can do, how we set it up, and what to tell the next clients · internal, for "
       "Frank and Ed · December 1, 2026", SUB)]

# 1 -----------------------------------------------------------------------------------------------------------------
s += [p("1. The short version (for sales calls)", H2),
      p("Skimmer is where the client runs the pool business (customers, routes, work orders, quotes, invoices). The CRM is "
        "where leads come in and get worked (calls, texts, forms, ads, pipeline, follow-ups, reviews). Skimmer has a "
        "<b>native CRM integration</b> in its Integrations Center, so the two talk to each other without Zapier and without "
        "the Skimmer Enterprise plan. I built the full setup for The Pool Keepers (Nathan) in November and tested every "
        "piece live, so this is what we can now offer any Skimmer client:"),
      bullets([
          "<b>No double entry.</b> A lead that becomes a customer ends up in both systems, created once.",
          "<b>The pipeline updates itself from Skimmer.</b> When the client sends a quote, the quote is approved, the lead "
          "becomes a customer, a weekly route is added or a job is finished in Skimmer, the CRM sees it (about once an hour) "
          "and moves the card / starts or stops the right automation.",
          "<b>Sales follow-ups stop on their own</b> once Skimmer shows the lead got a quote or became a customer, so a "
          "new customer never gets a \"still interested?\" text.",
          "<b>Quote follow-ups driven by Skimmer:</b> they start when Skimmer logs the quote as sent and stop when Skimmer "
          "logs it as approved.",
          "<b>Reviews at the right moment:</b> our review gate (private score first, happy customers to Google) fires a few "
          "days after Skimmer marks a one-time job finished, or about 90 days after a weekly route starts.",
          "<b>Retention:</b> win-back text when Skimmer marks a customer inactive; optional office alert when a customer "
          "is marked past due.",
      ]),
      callout("<b>One-line pitch:</b> \"Keep running your business in Skimmer exactly as you do today. The CRM catches every "
              "lead, follows up until Skimmer shows a quote or a new customer, and then asks your happy customers for "
              "Google reviews, all without your team typing anything twice.\"", GOOD)]

# 2 -----------------------------------------------------------------------------------------------------------------
s += [p("2. What the client needs", H2),
      table([
          ["Item", "Who", "Notes"],
          ["Skimmer account with admin access", "Client", "The integration is set up inside Skimmer (Integrations Center). "
           "Ask the client to add me as an admin user (view is enough for the review; the client or I click the changes)."],
          ["CRM sub-account (our snapshot)", "Us", "The account the client actually uses every day. Pool Keepers had an old "
           "copy too; connecting the wrong one is the #1 mistake (section 8)."],
          ["CRM key (Private Integration token) + Location ID", "Me", "I create the key in the client's sub-account and send "
           "it with the Location ID. The client (or I, with access) pastes both into Skimmer."],
          ["Clean emails on customers", "Client", "Skimmer and the CRM match people by email. Missing or shared emails = "
           "duplicates or missed updates."],
          ["A few decisions (section 10)", "Client", "Who converts leads, who asks for reviews, alert recipients, wording."],
          ["Skimmer Enterprise / API / Zapier", "Not needed", "The native integration covers everything in this document. "
           "The public API and webhooks are Enterprise only; Zapier only has a \"new customer\" trigger."],
      ], [1.9 * inch, 0.8 * inch, 4.3 * inch])]

# 3 -----------------------------------------------------------------------------------------------------------------
s += [p("3. How the connection works", H2),
      p("It is not real time. Skimmer checks on a schedule (polling). Everything we promise has to live with these delays:"),
      table([
          ["Direction", "What moves", "How often"],
          ["CRM to Skimmer", "<b>Lead conversion:</b> a CRM card that reaches a chosen pipeline stage becomes a Skimmer "
           "customer (+ service location, optional work order).", "Every 15 min"],
          ["CRM to Skimmer", "<b>Contact updates:</b> name, phone, email, address changes. Careful: it can also create a "
           "Skimmer customer from a CRM contact that just got an address + email (seen at Pool Keepers on 11/20).",
           "Every 30 min"],
          ["CRM to Skimmer", "<b>Initial import:</b> a one-time push of the CRM contacts into Skimmer.", "Once"],
          ["Skimmer to CRM", "<b>Customer updates:</b> changes to existing customers.", "Daily"],
          ["Skimmer to CRM", "<b>Activity notes:</b> every relevant event becomes a note on the CRM contact. "
           "<b>This is what powers all our automations</b> (section 5).", "About hourly"],
      ], [1.2 * inch, 4.8 * inch, 1.0 * inch]),
      Spacer(1, 4),
      callout("How the CRM reacts: a workflow with the trigger <b>Note Added</b> copies the note text into a contact field "
              "(\"Skimmer Last Note\") and branches on the event name at the start of the note. Tested live: the trigger fires "
              "and the full note text is available. Nothing is sent to the customer by this alone; each automation decides.",
              SOFT)]

# 4 -----------------------------------------------------------------------------------------------------------------
s += [p("4. Every Skimmer setting and what I recommend", H2),
      p("Skimmer &gt; Integrations Center &gt; CRM integration &gt; Manage &gt; Configure (Next through the steps, "
        "<b>Finish</b> at the end):"),
      table([
          ["Setting", "Recommended", "Why"],
          ["Connection (key + Location ID)", "The live sub-account", "Check the Location ID against the account the client "
           "logs into. Remove any old key from the old account afterwards."],
          ["Initial import", "<b>Off</b>", "Pushing 1,000+ CRM contacts (old callers, spam, leads) into Skimmer turns them "
           "into customers. Existing Skimmer customers come into the CRM by our import instead (section 9, step 3)."],
          ["Lead conversion (CRM to Skimmer)", "<b>Depends who converts</b>", "If the client converts in Skimmer (quote "
           "approval, like Pool Keepers): <b>off</b>, so only one system creates the customer. If the client works deals in "
           "the CRM: on, with the trigger stage below."],
          ["Trigger pipeline / stage", "Our Won stage (e.g. Pool Leads &gt; Won - Weekly Pool Service)", "Never New Lead: "
           "that would turn every lead into a customer. Skimmer allows one stage."],
          ["Create work order on that stage", "Off at first", "Turn on only if the client wants Skimmer to open the first "
           "visit automatically (type, date, assigned tech are set here)."],
          ["Contact update sync", "On, but watch it", "Keeps data in sync; see the auto-created customer risk above. If the "
           "client only wants customers from Won, ask Skimmer support how to limit it."],
          ["Skimmer to CRM customer updates", "On", "Keeps CRM contacts current."],
          ["Activity notes", "<b>On (required)</b>", "Without notes, none of the automations in section 6 can run."],
          ["Contact field mapping", "Name, email, mobile, billing address", "Default mapping is right."],
          ["Service location mapping", "Address + body of water defaults", "Defaults: rate type, labor cost, minutes at "
           "stop, body of water (\"Pool\", 0 gal). Ask the client for their usual values."],
          ["Tags", "Leave as is", "Skimmer adds its own \"Created/Updated from GoHighLevel\" tags on its side only."],
          ["Lead source for new customers", "<b>A real source</b> (e.g. \"Website / CRM lead\")", "Default is a fixed "
           "\"Customer referral\" for everyone, which ruins the client's referral reports."],
      ], [1.75 * inch, 1.75 * inch, 3.5 * inch])]

# 5 -----------------------------------------------------------------------------------------------------------------
s += [p("5. What Skimmer tells the CRM (the note events)", H2),
      p("Each note starts with a fixed event name. These are the ones I have seen on real customers, and what each one "
        "lets us do:"),
      table([
          ["Skimmer event (start of note)", "Meaning", "What we can do with it"],
          ["CustomerAdded", "New customer created (includes lead source)", "Tag as customer, stop lead follow-ups, move the "
           "open card to Won."],
          ["CustomerStatusChanged ... Active", "Customer (re)activated", "Same as above; reactivations leave the win-back."],
          ["CustomerStatusChanged ... Inactive", "Customer cancelled / paused", "Card to Lost, win-back text after ~45 days."],
          ["QuoteSent", "Quote sent from Skimmer", "Stop lead follow-ups; start quote follow-ups; long follow-up 90 days later "
           "if never approved."],
          ["QuoteApproved", "Quote approved", "Stop quote follow-ups immediately."],
          ["RouteAssignmentAdded / Updated", "Weekly route added or changed", "Tells weekly from one-time: card to Won - "
           "Weekly; review invite ~90 days after the route starts."],
          ["WorkOrderScheduled", "Job scheduled", "Card to Won - One Time if no route; stops quote follow-ups."],
          ["WorkOrderFinished", "Job done", "Review invite a few days later (one-time jobs)."],
          ["InvoicePaid", "Invoice paid", "Available; no automation on it today."],
          ["CustomerMarkedPastDue", "Invoice overdue (\"Invoice N overdue\")", "Optional internal alert to the office. "
           "Skimmer already reminds the customer, so we never text them."],
      ], [1.85 * inch, 1.75 * inch, 3.4 * inch]),
      Spacer(1, 4),
      callout("Not available: <b>declined quotes</b> (no note seen), anything in real time, and anything the client did not do "
              "in Skimmer. Skimmer's own messages (On My Way, service finished, invoices, quotes, payment reminders) stay "
              "in Skimmer and the CRM never repeats them.")]

# 6 -----------------------------------------------------------------------------------------------------------------
s += [p("6. Automation menu we can offer", H2),
      p("On top of the standard snapshot (lead capture, alerts, missed-call text back, pipeline, review gate). The client "
        "picks; everything starts in draft and goes live after their OK on the wording."),
      table([
          ["Automation", "Starts on", "Stops on / notes", "Pool Keepers"],
          ["Card to Won when Skimmer converts", "CustomerAdded / Active (lead contacts only)", "Never touches long-time "
           "customers. Weekly vs one-time picked by route vs work order.", "Live"],
          ["Existing customer guard", "CustomerAdded / Active", "Tags \"existing customer\" so lead flows skip them.", "Built"],
          ["Missed call text (M1) + next-day check (M3)", "Missed call", "Stops if they text back or we have an answered "
           "call.", "Build after wording"],
          ["Lead follow-ups (M3-M5)", "New lead with no reply", "Reply, answered call, QuoteSent, card Won/Lost.",
           "Build after wording"],
          ["Quote follow-ups (M6-M7)", "QuoteSent", "QuoteApproved (either quote if two open). Business hours, 1+ day "
           "apart because of the hourly delay.", "Build after wording"],
          ["Private check-in (M12)", "~90 days after route start / few days after job finished", "Separate from the "
           "review invite.", "Build after wording"],
          ["Review invite (M13)", "Same timing", "All served customers; existing ones in small batches over weeks.",
           "Build after wording"],
          ["Low review alert", "Review of 3 stars or less", "Text + email to the owner; public reply instead of a text.",
           "Build"],
          ["Long follow-up (M17)", "90 days after QuoteSent", "Only if never approved, not a customer, not opted out.",
           "Build after wording"],
          ["Win-back", "Inactive", "~45 days later, client-approved text.", "Wording pending"],
          ["Past-due office alert", "CustomerMarkedPastDue", "Internal only.", "Nathan decides on launch call"],
          ["Declined quote (M16)", "n/a", "Skimmer doesn't log it.", "Off"],
      ], [1.65 * inch, 1.55 * inch, 2.75 * inch, 1.05 * inch])]

# 7 -----------------------------------------------------------------------------------------------------------------
s += [p("7. Who owns what (avoid sending things twice)", H2),
      table([
          ["Topic", "Skimmer", "CRM", "Rule"],
          ["Lead capture, alerts, missed calls", "", "Yes", "Always CRM."],
          ["Lead record in Skimmer", "Website form can create it", "Card + alert", "Both can exist; CRM card is the sales view."],
          ["Lead to customer", "Quote approval", "Won stage", "<b>Pick one.</b> If Skimmer converts, CRM conversion off."],
          ["Quotes, On My Way, invoices, payment reminders", "Yes", "", "Always Skimmer."],
          ["Service feedback / reviews", "Free feedback on tickets; Google reviews add-on is paid", "Review gate to Google",
           "<b>Pick one</b> asker. Pool Keepers chose ours."],
          ["Win-back, long follow-ups", "", "Yes", "CRM."],
      ], [1.75 * inch, 1.6 * inch, 1.2 * inch, 2.45 * inch])]

# 8 -----------------------------------------------------------------------------------------------------------------
s += [p("8. What went wrong at Pool Keepers (so it doesn't happen again)", H2),
      bullets([
          "<b>Wrong account.</b> Skimmer was first connected to an old copy of the CRM account. Always confirm the Location ID "
          "is the account the client logs into.",
          "<b>Initial import on</b> after we agreed off. Re-check the settings screen yourself after the client saves.",
          "<b>Trigger stage = New Lead</b> in the wrong pipeline. It would have made every lead a customer.",
          "<b>Zero cards in the pipeline</b>, because our lead flows were still in draft waiting for the client's OK, so the "
          "Won trigger could never fire. Lead flows go live first.",
          "<b>Lead source fixed to \"Customer referral\"</b> for every customer created from the CRM.",
          "<b>Contact sync created a customer by itself</b> for a contact that got an address and email, with no card.",
          "<b>Two review askers</b> (Skimmer service feedback + our review gate). Decide one before launch.",
      ], SM)]

# 9 -----------------------------------------------------------------------------------------------------------------
s += [p("9. Onboarding steps for the next Skimmer client", H2),
      table([
          ["#", "Step", "Who", "When"],
          ["1", "Sales call: confirm they use Skimmer, ask the questions in section 10.", "Frank / Ed",
           "Before kickoff"],
          ["2", "Client adds me as admin in Skimmer; I review every setting (view only) and send a short plan.", "Client, me",
           "Week 1"],
          ["3", "Bring current customers into the CRM from a Skimmer customer export (tagged as customers, so lead flows "
           "skip them). Better than the initial import.", "Client exports, I import", "Week 1"],
          ["4", "I create the CRM key, client pastes key + Location ID in Skimmer and applies section 4 settings (or I do it "
           "with access). I verify the connection with a test contact.", "Me + client", "Week 1"],
          ["5", "Lead flows live first (cards + alerts), then the Skimmer note automations in draft.", "Me", "Week 1-2"],
          ["6", "Client approves wording (we send the message packet with M-numbers); I test every path with test "
           "contacts and delete them.", "Client, me", "Week 2"],
          ["7", "Launch call with Frank/Ed + me: walk through the CRM, where to look, what Skimmer triggers. Then go live.",
           "All", "Week 2-3"],
          ["8", "First week check: real notes arriving, cards moving, no duplicates, no double messages.", "Me", "After launch"],
      ], [0.3 * inch, 4.3 * inch, 1.3 * inch, 1.1 * inch])]

# 10 ----------------------------------------------------------------------------------------------------------------
s += [KeepTogether([p("10. Questions to ask the client (copy into the sales notes)", H2),
      table([
          ["#", "Question", "Why it matters"],
          ["1", "Where do website leads go today: Skimmer, the CRM, or both?", "Decides which form stays on the site."],
          ["2", "Who turns a lead into a customer: quote approval in Skimmer, or your team marking Won?", "Turns CRM "
           "lead conversion on or off (no duplicates)."],
          ["3", "Weekly service, one-time jobs, or both?", "Two Won stages, different review timing."],
          ["4", "Do you use Skimmer's service feedback or its paid reviews add-on?", "Only one system asks for reviews."],
          ["5", "Who gets lead alerts (phones and emails)?", "Alert recipients."],
          ["6", "Do you want an office alert for past-due customers?", "Skimmer already reminds the customer."],
          ["7", "Win-back for cancelled customers? After how long?", "Default 45 days, their wording."],
          ["8", "How many customers in Skimmer, and can you export them?", "Import plan, batch size for review invites."],
          ["9", "Default rate type, labor cost and minutes per stop?", "Service location defaults in Skimmer."],
          ["10", "Which lead source name should CRM customers get in Skimmer?", "Keeps their reports honest."],
      ], [0.3 * inch, 3.9 * inch, 2.8 * inch])])]

# 11 ----------------------------------------------------------------------------------------------------------------
s += [p("11. Limits (don't promise these)", H2),
      bullets([
          "Real time. Updates take up to about an hour from Skimmer, 15-30 minutes to Skimmer.",
          "Automations on declined quotes, or on anything Skimmer doesn't log as a note.",
          "Creating Skimmer customers from every CRM contact (we don't want that anyway).",
          "Two-way sync of quotes, invoices or payments: the CRM only sees the event, not the document or the amount.",
          "Knowing which customer left a Google review (Google doesn't say); we reply publicly instead.",
          "Without the activity notes setting on, none of the Skimmer-driven automations work.",
      ], SM),
      Spacer(1, 6),
      callout("Status at Pool Keepers today: connection verified on the live account; \"card to Won when Skimmer converts\" is "
              "live; the rest is built or ready to build and waits for Nathan's wording edits and alert recipients, then a "
              "launch call with you and me. Any questions on a new client, send them my way before the sales call and I'll "
              "check their Skimmer setup with them.", SOFT)]

doc = SimpleDocTemplate(OUT, pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.7 * inch,
                        bottomMargin=0.8 * inch, title="Skimmer + CRM integration playbook", author="Pedro, Pool Profits")
doc.build(s, onFirstPage=footer, onLaterPages=footer)
print(OUT)
