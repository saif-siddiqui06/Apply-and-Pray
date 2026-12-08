'''
Answers common application fields from your config files (personals.py, questions.py).
Returns `None` when the field isn't a known profile detail, the answer finder then tries saved answers, AI and the popup.
'''

import os
import re

from config.personals import first_name, middle_name, last_name, phone_number, current_city, street, state, zipcode, country, gender, ethnicity, disability_status, veteran_status
from config.questions import years_of_experience, require_visa, website, linkedIn, desired_salary, current_ctc, notice_period, linkedin_headline, linkedin_summary, cover_letter, recent_employer
from config import questions as _questions   # Education answers (newer settings, read with getattr so older configs still work)
from config.secrets import username as linkedin_login_email
from modules.answer_store import match_option

try:
    from config.personals import email as configured_email
except ImportError:
    configured_email = ""

EMAIL = (configured_email or "").strip() or (linkedin_login_email if "@" in linkedin_login_email and linkedin_login_email != "username@example.com" else "")
FIRST, MIDDLE, LAST = first_name.strip(), middle_name.strip(), last_name.strip()
FULL_NAME = " ".join(part for part in (FIRST, MIDDLE, LAST) if part)

_YES_NO_START = re.compile(r'^(are|do|did|does|would|will|can|could|have|has|is|were|should)\b')


_COUNTRY_CODES = {"india": "91", "united states": "1", "usa": "1", "us": "1", "canada": "1", "united kingdom": "44", "uk": "44", "australia": "61",
                  "germany": "49", "france": "33", "singapore": "65", "united arab emirates": "971", "uae": "971", "netherlands": "31", "ireland": "353"}


def international_phone(number: str) -> str:
    '''Phone number with your country code, Eg: "+919876543210", for phone boxes that start with a "+" country code.'''
    digits = re.sub(r'\D', '', number or "")
    code = _COUNTRY_CODES.get((country or "").strip().lower(), "")
    if not code or digits.startswith(code) and len(digits) > 10: return "+" + digits
    return "+" + code + digits


def with_https(url: str) -> str:
    url = (url or "").strip()
    if url and not url.lower().startswith(("http://", "https://")): url = "https://" + url
    return url


def _salary(label: str, amount: int) -> str:
    if "lakh" in label or "lpa" in label: return str(round(amount / 100000, 2))
    if "month" in label: return str(round(amount / 12))
    return str(amount)


def _placeholder(text: str, placeholder: str) -> str:
    text = (text or "").strip()
    return "" if text.lower() == placeholder.lower() else text


def resolve_resume_path(path: str) -> str | None:
    '''Finds the resume file whether `path` is absolute, relative to where the bot runs, or relative to the project's parent folder.'''
    project_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates = [path, os.path.join(project_dir, path), os.path.join(os.path.dirname(project_dir), path)]
    project_name = os.path.basename(project_dir)
    normalized = path.replace("\\", "/")
    if normalized.startswith(project_name + "/"): candidates.append(os.path.join(project_dir, normalized[len(project_name) + 1:]))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate): return os.path.abspath(candidate)
    return None


# "I agree to the terms" boxes (ticked) and newsletter / job-alert boxes (never ticked)
CONSENT_WORDS = re.compile(r'agree|consent|acknowledg|privacy|terms|t&c|certify|confirm|i understand|accurate|i have read|declar|accept')
MARKETING_WORDS = re.compile(r'newsletter|marketing|promotion|job alert|round-up|roundup|subscribe|updates about|sms|text message|similar jobs|future (jobs|opportunities|openings)')


def profile_answer(field: dict, resume_path: str | None = None, job_location: str = "", job_title: str = "") -> str | None:
    '''
    Returns your answer for `field` from the config files, or `None` if it's not a profile detail.
    * For file fields returns the resume path, for single consent checkboxes returns "check".
    '''
    label = (field.get("label") or "").lower().strip()
    name = f'{field.get("name", "")} {field.get("id", "")}'.lower()
    auto = field.get("autocomplete", "")
    kind = field.get("kind", "")
    text = f"{label} {name}"
    yes_no_question = bool(_YES_NO_START.match(label))

    if kind == "password": return None   # Only the sign-up / sign-in step types passwords, never the answer finder

    if kind == "file":
        if "autofill" in text or "cover" in text: return None
        if any(word in text for word in ("resume", "résumé", "cv", "curriculum")): return resume_path
        return None

    if kind == "checkbox":
        consent = bool(CONSENT_WORDS.search(label)) and not MARKETING_WORDS.search(label)
        first_person = label.startswith(("i ", "i'", "by checking", "by submitting"))
        # Terms / declaration boxes are often not marked required, the form then refuses to send ("Please acknowledge the terms")
        return "check" if consent and (field.get("required") or first_person or re.search(r'terms|t&c|acknowledg|declar|privacy policy', label)) else None

    # Names
    if not yes_no_question:
        if auto == "given-name" or re.search(r'\bfirst[\s_-]*name\b|\bfirstname\b|\bgiven name\b', text) and "last" not in label: return FIRST
        if auto == "family-name" or re.search(r'\blast[\s_-]*name\b|\blastname\b|\bsurname\b|\bfamily name\b', text) and "first" not in label: return LAST
        if re.search(r'\bmiddle[\s_-]*name\b', text): return MIDDLE or None
        if auto == "name" or label in ("name", "full name", "your name", "legal name", "full legal name", "first and last name", "name (first and last)") or name.strip() in ("name", "full_name", "fullname", "name name"): return FULL_NAME
        if "preferred name" in label: return FIRST
        if re.fullmatch(r'(name )?(prefix|salutation|honorific|title \(mr.{0,20}\))( \(optional\))?', label):
            return {"male": "Mr", "female": "Ms"}.get((gender or "").strip().lower())

    # Contact
    if auto == "email" or kind == "email" or re.search(r'\be-?mail\b', label): return EMAIL or None
    if "country code" in text or "phone code" in text: return country
    if auto.startswith("tel") or kind == "tel" or re.search(r'\b(phone|mobile|contact number|cell)\b', label): return phone_number

    # Links
    if re.search(r'linked ?in', text): return with_https(linkedIn) if linkedIn else None
    if "github" in text or "twitter" in text or "x.com" in text: return None
    if re.search(r'\b(website|portfolio|personal site|blog)\b', label): return with_https(website) if website else None

    # Location
    if not yes_no_question:
        if re.search(r'\b(street|address line|address 1|address)\b', label) and "email" not in label: return street or None
        if re.search(r'\b(zip|postal|pin ?code|pincode)\b', label): return zipcode or None
        if re.search(r'\bcity\b', label): return current_city or job_location or None
        if re.search(r'\b(state|province|region)\b', label) and "statement" not in label: return state or None
        if re.search(r'\bcountry\b|\bcntry\b', label): return country or None
        if re.search(r'\b(location|where are you based|where do you live|currently located|current location)\b', label):
            if "relocat" in label or "willing" in label: return None
            return ", ".join(part for part in (current_city, country) if part) or job_location or None

    # Work
    # "Job Position" / "Which role are you applying for?": the LinkedIn job title, used only if it matches one of the choices
    if job_title and re.search(r'\b(job position|job role|job title|position (you are )?applying|role (you are )?applying|applying for|applied for|desired (role|position)|target(ing|ed)? (role|position|job)|interested position|select (the )?(position|role|domain|internship))\b|^(position|role|domain|internship|profile)$', label):
        return job_title
    if not yes_no_question and re.search(r'\boccupation\b|^(current )?(designation|job title|title)( / (occupation|designation))?$', label) \
            and not re.search(r'appl(y|ied|ying)', label):
        if str(years_of_experience).strip() in ("0", ""): return "Fresher"
    if not yes_no_question:
        if (re.search(r'\b(current|present|most recent) (company|employer|organi[sz]ation)\b', label) and not re.search(r'\bnotice\b|\bctc\b|\bsalary\b', label)) \
                or name.strip() in ("org", "org org", "company"): return recent_employer or None
        if re.search(r'\bmonths? of (professional |work |relevant |total )?experience\b|\badditional months\b', label): return "0"   # Experience is counted in whole years
        if re.search(r'\byears? of (professional |work |relevant |total )?experience\b|\bhow many years\b|\bexperience \(years\)|\b(total |work )?experience (in|\(in) years\b', label) \
                or re.fullmatch(r'(total |overall |work |relevant )?(work )?experience', label) \
                or re.fullmatch(r'(please )?(select|enter|choose|what is|mention)? ?(your )?(total |overall |relevant )?(professional |work |industry )?experience( \(.{0,20}\))?\??', label): return years_of_experience
    if re.search(r'^what is your (salary |ctc |pay )?expectations?\??$|^(salary |ctc )?expectations?\??$', label): return _salary(label, desired_salary)
    if re.search(r'how soon can you (join|start)|when can you (join|start)|joining (time|period|date)|availability to (join|start)|days to join|time to join'
                 r'|(be able|available) to (begin|start|join)|when (would|could|will) you (be able to )?(begin|start|join)|earliest (start|joining|possible start)', label):
        if "month" in label: return str(notice_period // 30)
        if "week" in label: return str(notice_period // 7)
        if "day" not in label and kind in ("text", "textarea", "select", "single_select", "radio"):   # "When would you be able to begin?" in words
            return "Immediately" if int(notice_period or 0) <= 0 else f"In {notice_period} days (notice period)"
        return str(notice_period)
    if "notice period" in label or "notice" in label and "days" in label:
        if "month" in label: return str(notice_period // 30)
        if "week" in label: return str(notice_period // 7)
        return str(notice_period)
    if re.search(r'\b(salary|ctc|compensation|pay expectation|expected pay)\b', label):
        if re.search(r'\b(current|present)\b', label): return _salary(label, current_ctc)
        return _salary(label, desired_salary)
    if "sponsorship" in label or re.search(r'\bvisa\b', label): return require_visa

    # Education
    edu = lambda name: (str(getattr(_questions, name, "") or "").strip() or None) if not yes_no_question else None   # "Is your CGPA above 7?" is a Yes / No
    if re.search(r'(10th|\bx\b|class 10|ssc|matric|secondary school).{0,40}(percent|%|marks|score|cgpa|grade)|percentage in 10', text): return edu("percentage_10th")
    if re.search(r'(12th|\bxii\b|class 12|hsc|higher secondary|intermediate|puc).{0,40}(percent|%|marks|score|cgpa|grade)|percentage in 12', text): return edu("percentage_12th")
    if re.search(r'\b(c?gpa|grade point|cumulative grade)\b', text) and not re.search(r'10th|12th|class', text): return edu("cgpa")
    if re.search(r'(graduat\w*|passing|pass.?out|completion).{0,25}year|year\b.{0,20}(graduat|pass)|year of (graduation|passing|completion)|\bbatch\b', text): return edu("graduation_year")
    if not yes_no_question and re.search(r'highest (degree|qualification|education)|^(degree|qualification|education)$|educational qualification', label): return edu("highest_degree")
    if not yes_no_question and re.search(r'qualification.{0,10}(and|&|/).{0,10}(college|university|institut)', label):
        return ", ".join(part for part in (_degree_text(), _college()) if part) or None
    if not yes_no_question and re.search(r'\b(college|university|schools?|institut\w*)\b', label) and not re.search(r'year|percent|%|gpa|grade|marks|city|location|board|stream|degree|course', label):
        return _college()
    if not yes_no_question and re.search(r'\b(field|area|subject) of stud(y|ies)\b|\b(major|speciali[sz]ation|discipline|branch)\b', label):
        return _field_of_study()

    # Voluntary self-identification
    if re.search(r'\bgender\b|\bsex\b', label) and "orientation" not in label: return gender or None
    if re.search(r'\b(race|ethnicity|ethnic)\b', label): return ethnicity or None
    if "veteran" in label: return veteran_status or None
    if "disabilit" in label: return disability_status or None

    # Free text
    if re.search(r'how (did )?you (hear|heard|find|found|learn|learned|come across|came across)|where did you (hear|find)|\b(application|referral|job|candidate) source\b|^source$', label): return "LinkedIn"
    if "headline" in label: return linkedin_headline or None
    if kind == "textarea" and "cover letter" in label: return _placeholder(cover_letter, "Cover Letter") or None
    if kind == "textarea" and re.search(r'\b(summary|about yourself|tell us about you)\b', label): return linkedin_summary.strip() or None
    return None


# Bigger areas a country belongs to, for "Region" dropdowns that list continents instead of states
_WORLD_REGIONS = {"india": ["Asia Pacific", "APAC", "Asia", "South Asia", "APJ", "AMEA"], "singapore": ["Asia Pacific", "APAC", "Asia"],
                  "australia": ["Asia Pacific", "APAC", "Oceania"], "united states": ["North America", "Americas", "NA"], "canada": ["North America", "Americas"],
                  "united kingdom": ["Europe", "EMEA", "UK"], "germany": ["Europe", "EMEA"], "france": ["Europe", "EMEA"], "netherlands": ["Europe", "EMEA"],
                  "ireland": ["Europe", "EMEA"], "united arab emirates": ["Middle East", "EMEA", "MEA"]}
_DEMONYMS = {"india": "Indian", "united states": "American", "united kingdom": "British", "canada": "Canadian", "australia": "Australian",
             "germany": "German", "france": "French", "singapore": "Singaporean", "ireland": "Irish", "netherlands": "Dutch"}
_PLACE_LABEL = re.compile(r'\b(city|state|province|region|country|location|residence|reside|based|nationality|citizenship)\b')


def profile_alternatives(field: dict, job_location: str = "") -> list[str]:
    '''
    Other ways to give your profile answer when the dropdown's choices don't include it, in the order to try:
    "Region of Residence" -> your state, country, "Asia Pacific"...; "Job Location" -> the job's city first; "0" years -> "Fresher".
    '''
    label = (field.get("label") or "").lower()
    if _PLACE_LABEL.search(label):
        job_places = [part.strip() for part in (job_location or "").split(",") if part.strip()]
        mine = [current_city, state, country, _DEMONYMS.get((country or "").strip().lower(), "")] + _WORLD_REGIONS.get((country or "").strip().lower(), [])
        places = (job_places + mine) if re.search(r'\b(job|preferred|work|office|interview) location\b', label) else (mine + job_places)
        return [place for place in places if place]
    if "experience" in label and str(years_of_experience).strip() in ("0", ""):
        return ["0", "Fresher", "Fresh graduate", "Entry level", "No experience", "None", "Less than 1", "0-1", "< 1"]
    return []


# Your details + resume text (set by the bot at the start): "Have you worked with Databricks?" is answered from it when the AI can't answer
RESUME_TEXT = ""


def set_resume_text(text: str) -> None:
    global RESUME_TEXT
    RESUME_TEXT = text or ""


# "Have you worked with Databricks?", "Do you have experience in Microsoft Azure?", "Are you familiar with SQL?" -> the skill
_SKILL_QUESTION = re.compile(r'^(have you (ever )?(worked|work) (with|on|in)|do you have (any |prior |hands[- ]on |working |practical )?(experience|knowledge|exposure|expertise) (in|with|on|of)'
                             r'|are you (familiar|comfortable|proficient|experienced|skilled|good) (with|in|at)|do you know|have you used|have you (ever )?(built|deployed|developed|implemented|done))\s+(.+?)\??$')
_SKILL_FILLER = re.compile(r'\b(the|a|an|any|some|tools?|technolog(y|ies)|platforms?|frameworks?|concepts?|projects?|skills?|basics?|of|using|like|such as|etc)\b')


def _in_resume(skill: str) -> bool | None:
    """True / False when the skill is / isn't in your resume, None without resume text or for a vague skill."""
    text = " " + re.sub(r'[^a-z0-9+#.]+', ' ', RESUME_TEXT.lower()) + " "
    if len(text) < 200: return None
    words = [w for w in re.sub(r'[^a-z0-9+#.]+', ' ', _SKILL_FILLER.sub(' ', skill.lower())).split() if w]
    if not words or len(words) > 4: return None
    phrase = " ".join(words)
    if f" {phrase} " in text or f" {phrase.replace(' ', '')} " in text: return True   # "Data Bricks" / "Databricks"
    if len(words) == 1: return False
    return all(f" {w} " in text for w in words if len(w) > 2) or False   # "Microsoft Azure" when the resume says "Azure ... Microsoft"


def _education_line() -> str:
    """Your first (newest) education line of the resume, Eg: "<University>, <City> | M.Tech in Data Science 2024 - 2026"."""
    for line in RESUME_TEXT.splitlines():
        if re.search(r'universit|college|institute|\biit\b|\bnit\b|\bschool of\b', line, re.I) and 10 < len(line.strip()) < 200: return line.strip()
    return ""


def _college() -> str | None:
    """Your college / university, from the resume."""
    place = re.split(r'\||\s[•–—]\s', _education_line())[0].split(",")[0].strip()
    return place or None


_MONTH = r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?'


def _degree_text() -> str | None:
    """Your newest degree, Eg: "M.Tech in Data Science" (from the resume, else `highest_degree`)."""
    parts = _education_line().split("|", 1)
    degree = parts[1] if len(parts) > 1 else ""
    degree = re.sub(r'\b' + _MONTH + r'\s*\d{4}.*$|\b(19|20)\d{2}\b.*$', '', degree, flags=re.I).strip(" ,-–—\ufffd")
    return degree or (str(getattr(_questions, "highest_degree", "") or "").strip() or None)


def _field_of_study() -> str | None:
    """Eg: "Data Science" from "M.Tech in Data Science"."""
    match = re.search(r'\bin\s+([A-Za-z][A-Za-z &/]+)', _degree_text() or "")
    return match.group(1).strip() if match else None


def _degree_level() -> str | None:
    """"PG" (a master's done), "UG" (a bachelor's), or None if neither your settings nor your resume say."""
    text = f'{getattr(_questions, "highest_degree", "") or ""} {RESUME_TEXT}'.lower()
    if re.search(r'\bm\.?\s?tech\b|\bm\.?\s?e\b(?! ?-)|\bm\.?\s?sc\b|\bmba\b|\bmca\b|\bmaster|\bpost ?graduat|\bm\.?\s?s\b(?= in)', text): return "PG"
    if re.search(r'\bb\.?\s?tech\b|\bb\.?\s?e\b(?! ?-)|\bb\.?\s?sc\b|\bbca\b|\bbba\b|\bbachelor|\bb\.?\s?com\b|\bgraduat', text): return "UG"
    return None


# Questions nearly every applicant answers the same way. Used only when your saved answers, profile and AI had no answer, before the popup
_WILLING = re.compile(r'\b(ready|willing|comfortable|open|able|okay|ok|happy|available|fine) (to |with |for )?(work|relocat|commut|travel|join|attend|meet|come|be based|go|report|start)')
_WILLING_CHOICE = re.compile(r'\b(work|working) (from|in|at) (the )?(office|location|site|client)|\bin[- ]person\b|\bon[- ]?site\b|\bhybrid\b|\brelocat')   # Only with Yes / No choices
_AGREE = re.compile(r'\b(agree|acknowledge|confirm|accept|consent|certify|declare|understand)\b')


def fallback_answer(field: dict, options: list[str] | None = None, job_location: str = "") -> str | None:
    '''A safe usual answer ("Yes" to "Are you willing to work from the office?", "Acknowledge" to "Please confirm you read the privacy notice"), or None.'''
    label = (field.get("label") or "").lower()
    kind = field.get("kind", "")
    if not label or kind in ("file", "password", "checkbox"): return None

    def pick(*answers: str) -> str | None:
        if not options: return answers[0]
        for answer in answers:
            for option in options:   # Yes / Acknowledge / I agree style options
                if re.match(r'\s*' + re.escape(answer.lower()) + r'\b', option.lower()): return option
        return None

    if _AGREE.search(label) and not MARKETING_WORDS.search(label):
        return pick("Yes", "I agree", "Agree", "Acknowledge", "I acknowledge", "Confirm", "I confirm", "Accept", "I accept", "I understand", "I have read", "Okay", "Ok", "Sure", "Will do", "Done")
    if _WILLING.search(label) or (options and _WILLING_CHOICE.search(label)):
        return pick("Yes", "I am", "I'm", "Sure", "Definitely")
    # "Have you worked with Databricks?": Yes if your resume mentions it, else No (honest, and the form can go on). Before the
    # "worked for this company" rules: "Have you worked with Python?" is a skill
    if options or kind in ("radio", "select", "single_select"):
        skill = _SKILL_QUESTION.match(label.strip())
        if skill:
            found = _in_resume(skill.group(skill.lastindex))
            if found is not None: return pick("Yes") if found else pick("No")
    # Freshers: no previous employer; nobody applying here worked for this company / a government before (asked as Yes / No)
    if re.search(r'(most recent|current|present|previous|last) (company|employer|organi[sz]ation|job)|recently worked|where (do|did) you (currently )?work'
                 r'|^(company|company name|employer|organi[sz]ation)( \(optional\))?$', label) \
            and not re.search(r'\bnotice\b|\bctc\b|\bsalary\b', label):
        if str(years_of_experience).strip() in ("0", "") and not (recent_employer or "").strip():
            return pick("Fresher", "None", "Not applicable", "N/A") if options else "Fresher (no previous employer)"
        return pick(recent_employer) if (options and recent_employer) else (recent_employer or None)
    if re.search(r'have you (ever )?(previously )?(worked|been employed|been an employee|interned) (at|for|with|by)|(directly )?employed by .{0,40}government|former employee', label):
        return pick("No", "I have not", "Never")
    # "Have you previously worked or are currently employed in any capacity (contractor, intern...) with Siemens?", "Do you currently work with
    # our Principal Accountant PWC?": No, unless it names your recent employer
    if re.search(r'^(have|are|do|did) you\b.{0,80}\b(employed|worked|work|employee)\b.{0,160}\b(with|for|at|by)\b', label) \
            and re.search(r'\b(capacity|employed|employee|conflict of interest|currently work (with|for|at) our|our (principal|auditor|accountant|client|partner))', label) \
            and not re.search(r'\b(experience|technolog|tools?|software|language)\b', label):
        employer = (recent_employer or "").strip().lower()
        if employer and employer not in ("fresher", "none", "n/a") and employer in label: return pick("Yes")
        return pick("No", "I have not", "Never")
    if re.search(r'\b(at least|over|above|older than) (the age of )?18\b|\b18 years (of age )?(or|and) (older|above)|\blegal (working )?age\b|\bminimum (legal |working |employment )*age\b|\bworking age\b', label):
        return pick("Yes", "I am")
    # "Have you ever been issued a Cisco Employee ID or Email Address?", "Do you have an employee ID with us?": not an employee here
    if re.search(r'\b(issued|given|have|had|hold|held)\b.{0,40}\b(employee|staff|worker) (id|number|email|badge)', label) and pick("No"):
        return pick("No", "I have not", "Never")
    if re.search(r'\boci\b|overseas citizen(ship)? of india|\bpio card\b', label) and pick("No"):
        return pick("No")
    # "Experience in Machine Learning?": your years of experience (0 for a fresher), only as a typed number
    if not options and re.match(r'^(how much |years of |total )?experience (in|with|on) ', label):
        return str(years_of_experience) if str(years_of_experience).strip() else None
    # "What is your proficiency level in SQL?": Intermediate when your resume has it, else Beginner
    level_of = re.search(r'proficiency( level)? (in|with|of|for) (.+?)\??$|how (proficient|good|strong|skilled) are you (in|with|at) (.+?)\??$|(.+?) proficiency( level)?\??$', label)
    if level_of:
        skill = next(group for group in (level_of.group(3), level_of.group(6), level_of.group(7)) if group)
        found = None if re.search(r"\b(english|hindi|language|communication|written|spoken|verbal)\b", skill) else _in_resume(skill)
        if found is not None:
            if found: return pick("Intermediate", "Proficient", "Good", "Advanced", "Moderate", "Working knowledge", "3") if options else "Intermediate"
            return pick("Beginner", "Basic", "Novice", "Elementary", "Limited", "1") if options else "Beginner"
    # "Current offer in hand?", "Do you have any other offers?": No
    if re.search(r'\boffers? in hand\b|\b(any|other|holding|hold) (an |any |other )*offers?\b', label):
        return pick("No", "None", "Not applicable", "N/A") if options else "No"
    # "What is your best work?": points to the projects in your resume / LinkedIn (the AI writes a better one when it's on)
    if not options and re.search(r'\bbest work\b|\bproud(est)? of\b|\bshowcase\b|\b(link|links) to (your )?(work|projects|portfolio)\b', label):
        links = ", ".join(link for link in (with_https(website) if website else "", with_https(linkedIn) if linkedIn else "") if link)
        return "My best work is in the projects section of my resume" + (f", and on {links}" if links else "") + "."
    # "Rate your communication skills on a scale of 10": a fair, confident 8 out of 10 (4 out of 5)
    scale = re.search(r'\b(rate|rating)\b.{0,80}\b(out of|scale of|scale|on a scale)\s*(\d+)|\b(1|0)\s*(-|to)\s*(10|5)\b.{0,40}\brate', label)
    if scale and re.search(r'\b(rate|rating)\b', label):
        top = int(next((g for g in (scale.group(3), scale.group(6)) if g), "10"))
        value = str(max(1, round(top * 0.8)))
        return pick(value) if options else value
    if re.search(r'\b(comfortable|ok|okay|fine|happy|willing)\b.{0,15}\b(with|for)\b.{0,40}\b(location|city|office|place|shift|timings?|hours)\b', label):
        return pick("Yes", "I am", "Sure")
    # "Are you legally authorized to work in the country?": yes, unless you need a visa (require_visa)
    if re.search(r'\b(legally )?(authori[sz]ed|eligible|permitted|allowed) to work\b|\bwork (permit|authori[sz]ation)\b|\bright to work\b', label):
        return pick("No") if str(require_visa).strip().lower() == "yes" else pick("Yes")
    # Education, from your degree (questions.py) or resume: "Have you completed: Bachelor's Degree?", "Type of degree: UG / PG"
    level = _degree_level()
    if level and re.search(r'\b(completed|earned|obtained|hold|have|finished|pursued)\b.{0,60}\b(bachelor|graduat|graduation|degree|b\.?\s?tech|b\.?e\b|12th|10th|diploma|master|post ?graduat)', label):
        if re.search(r'\b(phd|doctorate)\b', label): return pick("No")
        if re.search(r'\bmaster|post ?graduat|\bm\.?\s?tech\b|\bmba\b|\bm\.?sc\b', label): return pick("Yes" if level == "PG" else "No")
        return pick("Yes")
    if level and options and re.search(r'\btype of (degree|qualification|education)\b|\b(degree|qualification) (did|have) you\b|\bhighest (degree|qualification|education)\b|\b(ug|pg)\b', label):
        return pick("PG", "Post Graduate", "Postgraduate", "Post-Graduate", "Masters", "Master") if level == "PG" else pick("UG", "Under Graduate", "Undergraduate", "Graduate", "Bachelors", "Bachelor")
    # "Citizenship status": Citizen (India), never "Non Citizen (India)"
    if re.search(r'\bcitizenship status\b|\bare you a citizen\b', label) and options and country:
        own = [o for o in options if re.match(r'\s*(citizen|yes|' + re.escape(country.strip().lower()) + r')', o.lower()) and not re.search(r'\bnon\b|\bnot\b', o.lower())]
        if own: return own[0]
    if re.search(r'\b(nationality|citizenship)\b', label) and country:
        demonym = _DEMONYMS.get(country.strip().lower(), "")
        if not options: return demonym or country
        return (demonym and match_option(demonym, options)) or match_option(country, options)
    return None
