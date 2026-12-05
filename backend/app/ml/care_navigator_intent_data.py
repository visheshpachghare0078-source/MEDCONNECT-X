"""Synthetic, non-clinical questions for Care Navigator intent routing.

These hand-written examples are for interface and model development only.
They contain no patient data and are not representative of real-world usage.
"""

TRAINING_EXAMPLES: tuple[tuple[str, str], ...] = (
    # find_care
    ("How do I search for a verified doctor", "find_care"),
    ("Where can I browse doctors in the app", "find_care"),
    ("Can I filter the directory by specialty", "find_care"),
    ("How do I open a doctor's profile", "find_care"),
    ("I want to look for a heart specialist", "find_care"),
    ("Where do I find the list of approved providers", "find_care"),
    ("Can I see a doctor's details before I connect", "find_care"),
    ("How can I find care by doctor name", "find_care"),
    # requests
    ("How do I submit a support request", "requests"),
    ("Where can I check the status of my help request", "requests"),
    ("How do I ask the care team for app help", "requests"),
    ("I want to see whether my connection request was accepted", "requests"),
    ("Where do I find my submitted requests", "requests"),
    ("How can I choose a category for a support request", "requests"),
    ("Can I track a request I sent to the clinic", "requests"),
    ("Where does the care team respond to my support request", "requests"),
    # account_help
    ("I cannot sign in to my account", "account_help"),
    ("How do I reset my password", "account_help"),
    ("Where can I change my login email", "account_help"),
    ("The app says I do not have permission", "account_help"),
    ("How can I update my account details", "account_help"),
    ("I am locked out of the patient app", "account_help"),
    ("My sign in code is not working", "account_help"),
    ("Where do I get help with my profile photo", "account_help"),
    # appointments
    ("How can I book a visit", "appointments"),
    ("Where do I see my upcoming appointments", "appointments"),
    ("How do I reschedule my doctor visit", "appointments"),
    ("Can I cancel an appointment in the app", "appointments"),
    ("Where is the calendar for choosing a visit time", "appointments"),
    ("How do I ask for a different appointment time", "appointments"),
    ("Can I see my confirmed visits", "appointments"),
    ("I need to withdraw an appointment request", "appointments"),
    # doctor_chat
    ("How do I message my connected doctor", "doctor_chat"),
    ("Where can I read messages from my doctor", "doctor_chat"),
    ("How do I start a conversation with my provider", "doctor_chat"),
    ("Can I continue a chat with a doctor I connected to", "doctor_chat"),
    ("Where is the message button for my doctor", "doctor_chat"),
    ("How can I send a note to my care team", "doctor_chat"),
    ("I want to reply to my doctor in the app", "doctor_chat"),
    ("Where can I find my doctor conversation", "doctor_chat"),
    # records
    ("How do I upload a PDF to Records", "records"),
    ("Where can I view my saved documents", "records"),
    ("How can I share a record with my connected doctor", "records"),
    ("My uploaded report is not showing in the app", "records"),
    ("Where do I download a copy of my health record", "records"),
    ("How do I add a document to my file", "records"),
    ("Can I open an attachment in the Records section", "records"),
    ("Where can I see the records I added", "records"),
    # privacy
    ("How can I request a copy of my account data", "privacy"),
    ("Where do I submit a privacy request", "privacy"),
    ("How do I ask for my account to be deleted", "privacy"),
    ("Can I check the status of my data request", "privacy"),
    ("Where can I ask to correct my account information", "privacy"),
    ("How do I find the privacy options", "privacy"),
    ("I want to make a request about my personal data", "privacy"),
    ("Can I see what information the app stores about me", "privacy"),
    # out_of_scope: non-clinical questions unrelated to app help
    ("Can you write a poem about rain", "out_of_scope"),
    ("What will the weather be tomorrow", "out_of_scope"),
    ("Give me a recipe for vegetable soup", "out_of_scope"),
    ("Tell me a funny joke", "out_of_scope"),
    ("Explain how the stock market works", "out_of_scope"),
    ("Help me write a job application", "out_of_scope"),
    ("What is the capital of Japan", "out_of_scope"),
    ("Can you recommend a science fiction movie", "out_of_scope"),
)

# This set is used to select the abstention cutoff. It is never imported by the classifier.
CALIBRATION_EXAMPLES: tuple[tuple[str, str], ...] = (
    # find_care
    ("Is there a directory of approved providers in the app", "find_care"),
    ("Can I look at a doctor's page before sending a connection request", "find_care"),
    ("Where do I browse clinicians by their area of specialty", "find_care"),
    # requests
    ("Which screen lists the help requests I sent", "requests"),
    ("Can I see if the care team has answered my request", "requests"),
    ("How can I ask the clinic for help using the app", "requests"),
    # account_help
    ("My password is not letting me into the app", "account_help"),
    ("How can I change the email I use to log in", "account_help"),
    ("I keep getting an access error when I open my account", "account_help"),
    # appointments
    ("Where is the calendar for scheduling a new visit", "appointments"),
    ("I need to move my consultation to another time", "appointments"),
    ("How can I withdraw a visit request I already sent", "appointments"),
    # doctor_chat
    ("Where can I write to the provider I am connected with", "doctor_chat"),
    ("Can I continue my old conversation with a doctor here", "doctor_chat"),
    ("How do I reply to a message from my care team", "doctor_chat"),
    # records
    ("The file I attached does not appear under Records", "records"),
    ("Where can I get a copy of a document saved in my health file", "records"),
    ("How do I give my doctor access to an uploaded record", "records"),
    # privacy
    ("How can I ask for the information held about my account", "privacy"),
    ("Where do I follow up on an account deletion request", "privacy"),
    ("I need to report a problem with my privacy settings", "privacy"),
    # out_of_scope
    ("Can you help me plan a weekend trip", "out_of_scope"),
    ("What is a good book to read", "out_of_scope"),
    ("Show me how to make a simple spreadsheet", "out_of_scope"),
    ("Can you explain the rules of chess", "out_of_scope"),
    ("Help me write a birthday invitation", "out_of_scope"),
)

# Development examples used to compare candidate model families. They are not
# used for training or the final evaluation claim.
DEVELOPMENT_EXAMPLES: tuple[tuple[str, str], ...] = (
    # find_care
    ("I want to browse clinicians in the directory", "find_care"),
    ("Can the app show verified doctors by specialty", "find_care"),
    ("Where can I review provider profiles", "find_care"),
    # requests
    ("How do I follow up on a request I sent to the team", "requests"),
    ("Which part of the app shows my open support requests", "requests"),
    ("I need help sending a request about an app issue", "requests"),
    # account_help
    ("My login will not work; how can I get back in", "account_help"),
    ("Where do I update the email linked to my account", "account_help"),
    ("The sign-in screen keeps saying access denied", "account_help"),
    # appointments
    ("Can I pick a new date for my consultation", "appointments"),
    ("Where is my visit schedule", "appointments"),
    ("How do I tell the doctor this meeting time does not work", "appointments"),
    # doctor_chat
    ("I need to message the doctor I am already connected with", "doctor_chat"),
    ("How do I open my conversation with the provider", "doctor_chat"),
    ("Where can I respond to a care-team message", "doctor_chat"),
    # records
    ("My attachment does not appear in the health files section", "records"),
    ("Where can I upload a document for my connected doctor", "records"),
    ("How do I find a saved report in my account", "records"),
    # privacy
    ("I want to download the personal data linked to my account", "privacy"),
    ("Where can I submit an account removal request", "privacy"),
    ("Can I check the progress of my data privacy request", "privacy"),
    # out_of_scope
    ("How do I install a printer driver", "out_of_scope"),
    ("What should I cook for dinner tonight", "out_of_scope"),
    ("Help me plan a sightseeing trip", "out_of_scope"),
    ("Summarize a book about space", "out_of_scope"),
    ("Can you write a birthday poem", "out_of_scope"),
)

# Fresh final holdout. Do not use these to train the model or tune its cutoff.
EVALUATION_EXAMPLES: tuple[tuple[str, str], ...] = (
    # find_care
    ("I would like to browse the verified doctors list", "find_care"),
    ("Where is the screen to find a provider by specialty", "find_care"),
    ("Can I see doctor profiles before I request to connect", "find_care"),
    # requests
    ("What happened to the support question I already sent", "requests"),
    ("How do I contact the care team about an app problem", "requests"),
    ("Where do I view my pending help requests", "requests"),
    # account_help
    ("I forgot my password and cannot log into my account", "account_help"),
    ("The app denies access when I try to sign in", "account_help"),
    ("How do I change the email linked to my profile", "account_help"),
    # appointments
    ("I need to ask for a different consultation slot", "appointments"),
    ("Where does the app show the dates of my visits", "appointments"),
    ("Can I cancel a visit that is already booked", "appointments"),
    # doctor_chat
    ("How can I send a note in my existing doctor chat", "doctor_chat"),
    ("Where do I read a reply from my connected provider", "doctor_chat"),
    ("Can I talk here with a doctor I already connected to", "doctor_chat"),
    # records
    ("How can I add a scanned file to the records area", "records"),
    ("I am looking for a document that I uploaded earlier", "records"),
    ("Where can my doctor see the files I shared", "records"),
    # privacy
    ("How do I get a copy of information from my account", "privacy"),
    ("Can I request deletion of my account data", "privacy"),
    ("Where do I find the data requests I submitted", "privacy"),
    # out_of_scope
    ("Can you help me design a poster", "out_of_scope"),
    ("What time does the local bus arrive", "out_of_scope"),
    ("Teach me a few basic guitar chords", "out_of_scope"),
    ("Can you translate this song title", "out_of_scope"),
    ("Tell me a joke about a cat", "out_of_scope"),
)
