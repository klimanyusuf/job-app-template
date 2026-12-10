# Submitting applications in the browser

Claude fills the forms with the Claude in Chrome extension. Answers come from `config.json → profile`. The CV and cover letter come from the job's folder under `applications/`.

## General
- Open each application in a **new tab**.
- Text inputs in React forms need the native value setter, then `input`, `change` and `blur` events. Plain `el.value = …` is ignored.
- Upload files with the extension's file-upload tool on the `<input type=file>` element. Don't click "Upload": that opens a native file picker Claude can't see.
- After submitting, confirm success from the page (a confirmation URL or a "thank you" message) before logging `submitted`.
- If the submit button spins for more than 30 seconds, it's probably an invisible reCAPTCHA. Don't click again: that can create a duplicate. Log it for the owner to check.

## Ashby (jobs.ashbyhq.com/<company>/<id>/application)
- Fields are in `.ashby-application-form-field-entry` or `fieldset` elements.
- Yes/No questions are buttons. Radio groups: click the label.
- Location comboboxes: type the city, then pick the matching option (e.g. "Lagos, Nigeria"). Some forms list countries only.
- Resume: use the "Resume" file input, not the "Autofill from resume" one. Wait about 8 seconds for parsing.
- Submit by clicking "Submit Application". Success text: "successfully submitted". Errors read "Missing entry for required field".
- Check the whole form for sponsorship or work-authorization fields before you start: "we are not able to sponsor" sometimes appears only here.

## Greenhouse (job-boards.greenhouse.io/<company>/jobs/<id>)
- Text fields have ids (`first_name`, `last_name`, `email`, `phone`, `question_<n>`).
- Dropdowns: click the control, then click the option in `.select__menu [role=option]`.
- Phone country: type the country name and pick "<Country> +<code>".
- Location (City): type the city and pick it from the list.
- Success: the URL contains `/confirmation`.

## Lever, Workable, Teamtailor and other company sites
- Usually plain forms. Read every field's label and required flag before filling anything.
- Hidden honeypot fields (e.g. a second email field nobody can see) must stay empty.
- Cookie banners: decline non-essential cookies.

## Indeed Apply
- Steps: contact info → location → (out-of-country question) → resume → screener questions → review → submit.
- Use "Use a different resume" and upload the tailored PDF to the hidden file input.
- Do **one Indeed application at a time**. Starting a second can wipe one that's waiting for the owner.
- Indeed often shows a Cloudflare "Just a moment…" check. Wait, or leave it for the owner. Never try to solve it.

## Leave to the owner
Passwords and logins, account creation, CAPTCHAs and bot checks, assessments, e-signatures, arbitration agreements, legal or AI-policy attestations, "are you an AI or a human" questions, essays in their own words, and anything asking for an ID or passport number. Fill everything else, leave the tab open, and say exactly what's left.
