"""
ICT & C PROGRAMMING FUNDAMENTALS — QUIZ BANK DOCX GENERATOR
Run this script to create a formatted .docx quiz bank.
Requires: pip install python-docx
"""

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

# ============================================================
# QUIZ DATA
# ============================================================

ICT_QUIZ = [
    {"q": "The Third Generation Computer was made with ____.",
     "options": ["Vacuum Tube", "Discrete Components", "IC", "Bio Chips"],
     "answer": "C"},
    {"q": "Which of the following is NOT a component of an email address?",
     "options": ["@ symbol", "Domain name", "File extension", "Username"],
     "answer": "C"},
    {"q": "What is the term for gaining unauthorized access to someone's computer system?",
     "options": ["Phishing", "Hacking", "Spamming", "Encryption"],
     "answer": "B"},
    {"q": "Which of the following devices cannot be shared in a Network?",
     "options": ["CD Drive", "Printer", "Mouse", "Hard Disk"],
     "answer": "C"},
    {"q": "Which protocol is used to send emails?",
     "options": ["SMTP", "FTP", "HTTP", "SNMP"],
     "answer": "A"},
    {"q": "Which number system is usually followed in a typical 32-bit computer?",
     "options": ["2", "10", "16", "Octal"],
     "answer": "A"},
    {"q": "What does VPN stand for?",
     "options": ["Virtual Private Network", "Verified Personal Network",
                 "Virtual Public Network", "Virtual Protected Network"],
     "answer": "A"},
    {"q": "Which of the following are the cheapest memory devices in terms of Cost/Bit?",
     "options": ["Semiconductor memories", "Magnetic Disks",
                 "Compact Disks", "Magnetic Tapes"],
     "answer": "D"},
    {"q": "What is the primary purpose of an antivirus software?",
     "options": ["Protect against hardware damage", "Prevent overcharging of the device",
                 "Detect and remove malicious software", "Improve internet speed"],
     "answer": "C"},
    {"q": "Who is considered the father of the World Wide Web?",
     "options": ["Bill Gates", "Tim Berners-Lee", "Steve Jobs", "Vinton Cerf"],
     "answer": "B"},
    {"q": "A register organized to allow to move left or right operations is called a ____.",
     "options": ["Counter", "Loader", "Adder", "Shift register"],
     "answer": "D"},
    {"q": "What is the function of 'Incognito Mode' in web browsers?",
     "options": ["Speed up browsing", "Block all advertisements",
                 "Prevent browsing history and cookies from being saved",
                 "Encrypt web traffic"],
     "answer": "C"},
    {"q": "The BIOS is the abbreviation of ____.",
     "options": ["Basic Input Output System", "Best Input Output System",
                 "Basic Input Output Symbol", "Base Input Output System"],
     "answer": "A"},
    {"q": "Which shortcut key is used to refresh a webpage in most browsers?",
     "options": ["Ctrl + W", "F5", "Ctrl + T", "Shift + F"],
     "answer": "B"},
    {"q": "Which of the following is not anti-virus software?",
     "options": ["NAV", "F-Prot", "Oracle", "McAfee"],
     "answer": "C"},
    {"q": "The Internet was originally developed by:",
     "options": ["NASA", "Google", "ARPANET", "CERN"],
     "answer": "C"},
    {"q": "A Pixel is ____.",
     "options": ["A computer program that draws pictures",
                 "A picture stored in secondary memory",
                 "The smallest resolvable part of a picture",
                 "None of these"],
     "answer": "C"},
    {"q": "What does CC stand for in an email?",
     "options": ["Carbon Copy", "Content Copy", "Circular Copy", "Custom Copy"],
     "answer": "A"},
    {"q": "Memory unit is one part of:",
     "options": ["Input device", "Control unit", "Output device",
                 "Central Processing Unit"],
     "answer": "D"},
    {"q": "Which of the following is NOT considered as an example of cybercrime?",
     "options": ["Phishing", "Hacking", "Installing licensed software", "Spamming"],
     "answer": "C"},
    {"q": "Which of the following is a read-only memory storage device?",
     "options": ["Floppy Disk", "CD-ROM", "Hard Disk", "None of these"],
     "answer": "B"},
    {"q": "When was Gmail officially launched to the public?",
     "options": ["2002", "2004", "2006", "2008"],
     "answer": "B"},
    {"q": "What do you call the translator which takes assembly language program as input & produces machine language code as output?",
     "options": ["Compiler", "Interpreter", "Debugger", "Assembler"],
     "answer": "D"},
    {"q": "Which of the following is an example of biometric security?",
     "options": ["Password", "PIN", "Fingerprint scanner", "CAPTCHA"],
     "answer": "C"},
    {"q": "In a computer ____ is capable to store a single binary bit.",
     "options": ["Capacitor", "Flip flop", "Register", "Inductor"],
     "answer": "B"},
    {"q": "Gmail allows users to manage multiple accounts using:",
     "options": ["Gmail Dashboard", "Account Switcher",
                 "Email Aggregator", "Google Sync"],
     "answer": "B"},
    {"q": "Which device is used as the standard pointing device in a Graphical User Environment?",
     "options": ["Keyboard", "Mouse", "Joystick", "Trackball"],
     "answer": "B"},
    {"q": "Which of the following is NOT a basic precaution for online security?",
     "options": ["Using strong passwords", "Keeping your software updated",
                 "Sharing personal information on public forums",
                 "Enabling two-factor authentication"],
     "answer": "C"},
    {"q": "EPROM can be used for:",
     "options": ["Erasing the contents of ROM",
                 "Reconstructing the contents of ROM",
                 "Erasing and reconstructing the contents of ROM",
                 "Duplicating ROM"],
     "answer": "C"},
    {"q": "What is the maximum attachment size limit for a single email in Gmail?",
     "options": ["15 MB", "25 MB", "50 MB", "100 MB"],
     "answer": "B"},
    {"q": "Which technology is used in Compact Disks?",
     "options": ["Mechanical", "Electrical", "Electro-Magnetic", "Laser"],
     "answer": "D"},
    {"q": "Which of the following is NOT a Gmail feature?",
     "options": ["Google Meet integration", "Spam filtering",
                 "Offline email access", "Online gaming"],
     "answer": "D"},
    {"q": "A set of flip flops integrated together is called ____.",
     "options": ["Counter", "Adder", "Register", "None of the above"],
     "answer": "C"},
    {"q": "What is the role of a firewall in a computer system?",
     "options": ["Speed up processing",
                 "Monitor and control incoming and outgoing network traffic",
                 "Perform automatic software updates",
                 "Backup all system data"],
     "answer": "B"},
    {"q": "Which of the following is a programming language?",
     "options": ["Lotus", "Pascal", "MS-Excel", "Netscape"],
     "answer": "B"},
    {"q": "The first message sent over ARPANET was:",
     "options": ["Hello, World!", "LOGIN", "EMAIL TEST", "INFO TRANSFER"],
     "answer": "B"},
    {"q": "Which of the following is not Computer Hardware?",
     "options": ["Mouse", "Monitor", "Antivirus", "Printer"],
     "answer": "C"},
    {"q": "A password that combines uppercase, lowercase, numbers, and special characters is considered:",
     "options": ["Weak", "Strong", "Irrelevant", "Easy to guess"],
     "answer": "B"},
    {"q": "Which of the following is a storage device?",
     "options": ["Tape", "Hard Disk", "Floppy Disk", "All of the above"],
     "answer": "D"},
    {"q": "Which of the following is a valid email domain?",
     "options": ["myemail@domain.cmo", "myemail@domain.com",
                 "myemail.domain@com", "myemail@domain"],
     "answer": "B"},
    {"q": "____ has the shortest access times.",
     "options": ["Cache Memory", "Virtual Memory",
                 "Secondary Memory", "All of the above"],
     "answer": "A"},
    {"q": "What should you do if you receive an email from an unknown sender with an attachment?",
     "options": ["Open the attachment immediately",
                 "Delete the email without opening the attachment",
                 "Save the attachment for later",
                 "Respond to the email"],
     "answer": "B"},
    {"q": "Operating system, editors, and debuggers come under:",
     "options": ["System Software", "Application Software",
                 "Utilities", "None of the above"],
     "answer": "A"},
    {"q": "The process of converting data into a secure format that can only be accessed with a key is called:",
     "options": ["Decryption", "Encryption", "Compression", "Formatting"],
     "answer": "B"},
    {"q": "Which of the following are the best units of data on an external storage device?",
     "options": ["Bits", "Bytes", "Hertz", "Clock cycles"],
     "answer": "B"},
    {"q": "The process of storing emails in folders for better organization is known as:",
     "options": ["Email grouping", "Archiving", "Syncing", "Bookmarking"],
     "answer": "B"},
    {"q": "Which device is required for an Internet connection?",
     "options": ["Joystick", "Modem", "CD Drive", "Scanner"],
     "answer": "B"},
    {"q": "Who can access your Gmail if you use two-step verification?",
     "options": ["Anyone with your email address",
                 "Only someone with your password and verification code",
                 "Anyone with your password",
                 "No one, not even you"],
     "answer": "B"},
    {"q": "Which is a valid statement?",
     "options": ["1 KB = 1024 Bytes", "1 MB = 1024 Bytes",
                 "1 KB = 512 Bytes", "1 MB = 1000 Bytes"],
     "answer": "A"},
    {"q": "Which key combination is used to lock your computer screen?",
     "options": ["Alt + L", "Shift + L", "Windows + L", "Ctrl + L"],
     "answer": "C"},
]

C_PROG_QUIZ = [
    {"q": "Who is known as the father of the C programming language?",
     "options": ["Bjarne Stroustrup", "Dennis Ritchie",
                 "James Gosling", "Guido van Rossum"],
     "answer": "B"},
    {"q": "Which symbol is used to terminate a statement in C?",
     "options": [")", ".", ":", ";"],
     "answer": "D"},
    {"q": "Which data type is used to store a single character?",
     "options": ["string", "char", "int", "float"],
     "answer": "B"},
    {"q": "Which of the following is NOT a valid variable name in C?",
     "options": ["myVar", "_temp", "2ndValue", "var-2"],
     "answer": "C"},
    {"q": "What is the output of printf(\"%d\", 10 > 5);?",
     "options": ["10", "5", "1", "0"],
     "answer": "C"},
    {"q": "How do you declare a float variable?",
     "options": ["flt c=3.5;", "float c=3.5;",
                 "char c=3.5;", "string c=3.5;"],
     "answer": "B"},
    {"q": "What is the starting index of an array in C?",
     "options": ["1", "0", "-1", "Depends on the array type"],
     "answer": "B"},
    {"q": "Which operator is used to find the remainder of a division?",
     "options": ["/", "%", "&", "div"],
     "answer": "B"},
    {"q": "Which of the following is a valid comment in C?",
     "options": ["// This is a comment", "/* This is a comment */",
                 "Both a and b", "# This is a comment"],
     "answer": "C"},
    {"q": "What will the condition if (0) evaluate to?",
     "options": ["True", "False", "Undefined", "Error"],
     "answer": "B"},
    {"q": "Which function is used to take input in C?",
     "options": ["input()", "scanf()", "cin", "get()"],
     "answer": "B"},
    {"q": "What is the output of printf(\"%d\", 5 == 5);?",
     "options": ["0", "1", "True", "5"],
     "answer": "B"},
    {"q": "Which header file is required for printf() and scanf()?",
     "options": ["stdio.h", "math.h", "stdlib.h", "string.h"],
     "answer": "A"},
    {"q": "Which operator is used for logical AND in C?",
     "options": ["|", "&", "&&", "and"],
     "answer": "C"},
    {"q": "What will 5 / 2 return in C?",
     "options": ["2.5", "2", "3", "1"],
     "answer": "B"},
    {"q": "Which keyword is used to terminate a loop?",
     "options": ["exit", "break", "stop", "end"],
     "answer": "B"},
    {"q": "Which operator is used to access the address of a variable?",
     "options": ["*", "&", "@", "$"],
     "answer": "B"},
    {"q": "Which of the following is a Relational operator?",
     "options": ["+", ">", "-", "*"],
     "answer": "B"},
    {"q": "Which IDE is used to run a C programming?",
     "options": ["Cisco Packet Tracer", "Turbo C", "Photoshop", "Notepad"],
     "answer": "B"},
    {"q": "What will int x = 5 * 2; printf(\"%d\", x); output?",
     "options": ["10", "2.5", "7", "3"],
     "answer": "A"},
    {"q": "What is the output of printf(\"%c\", 'A' + 1);?",
     "options": ["A", "B", "65", "Error"],
     "answer": "B"},
    {"q": "What does an if statement do in C?",
     "options": ["Repeats a block of code",
                 "Executes a block of code if a condition is true",
                 "Skips a block of code",
                 "None of the above"],
     "answer": "B"},
    {"q": "Which statement is used to check multiple conditions in C?",
     "options": ["while", "for", "else if", "goto"],
     "answer": "C"},
    {"q": "If the condition in an if statement evaluates to false and NO else block is present, what happens?",
     "options": ["Program terminates",
                 "The else block (if present) is executed",
                 "The program skips the block and moves on",
                 "An error is generated"],
     "answer": "C"},
    {"q": "What is the purpose of the else block?",
     "options": ["Executes if the if condition is false",
                 "Executes if the if condition is true",
                 "Executes before the if block",
                 "Ensures the program ends"],
     "answer": "A"},
]


# ============================================================
# DOCX BUILDER
# ============================================================

def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    return h


def add_question(doc, num, item, section_label=""):
    """Add one question with options and answer key."""
    p = doc.add_paragraph()
    run = p.add_run(f"Q{num}. ")
    run.bold = True
    run.font.size = Pt(11)
    p.add_run(item["q"]).font.size = Pt(11)

    for letter, opt in zip("ABCD", item["options"]):
        op = doc.add_paragraph(style="List Bullet")
        op.paragraph_format.left_indent = Inches(0.5)
        op.paragraph_format.space_after = Pt(2)
        r = op.add_run(f"{letter}) {opt}")
        r.font.size = Pt(10.5)

    # Answer line
    ap = doc.add_paragraph()
    ap.paragraph_format.left_indent = Inches(0.5)
    ap.paragraph_format.space_after = Pt(10)
    ar = ap.add_run(f"Answer: {item['answer']}) {item['options']['ABCD'.index(item['answer'])]}")
    ar.italic = True
    ar.font.size = Pt(10)
    ar.font.color.rgb = RGBColor(0x00, 0x66, 0x00)


def build_docx():
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    # ---- Title Page ----
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title.add_run("ICT & C PROGRAMMING FUNDAMENTALS")
    tr.bold = True
    tr.font.size = Pt(22)
    tr.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr = subtitle.add_run("Final Corrected Quiz Bank")
    sr.font.size = Pt(16)
    sr.italic = True

    doc.add_paragraph()

    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ir = info.add_run(
        f"ICT Questions: {len(ICT_QUIZ)}\n"
        f"C Programming Questions: {len(C_PROG_QUIZ)}\n"
        f"Total Questions: {len(ICT_QUIZ) + len(C_PROG_QUIZ)}"
    )
    ir.font.size = Pt(12)

    doc.add_paragraph()
    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    nr = note.add_run("Answer key is included after each question.")
    nr.font.size = Pt(10)
    nr.italic = True
    nr.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    doc.add_page_break()

    # ---- ICT Section ----
    add_heading(doc, "SECTION A: ICT EXAMINATION", level=1)
    doc.add_paragraph()

    for i, item in enumerate(ICT_QUIZ, 1):
        add_question(doc, i, item)

    doc.add_page_break()

    # ---- C Programming Section ----
    add_heading(doc, "SECTION B: C PROGRAMMING FUNDAMENTALS", level=1)
    doc.add_paragraph()

    for i, item in enumerate(C_PROG_QUIZ, 1):
        add_question(doc, i, item)

    # ---- Answer Key Summary ----
    doc.add_page_break()
    add_heading(doc, "ANSWER KEY SUMMARY", level=1)

    # ICT Answer Table
    doc.add_heading("ICT Examination — Answer Key", level=2)
    table = doc.add_table(rows=1, cols=6)
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for idx, label in enumerate(["Q.No", "Answer", "Q.No", "Answer", "Q.No", "Answer"]):
        hdr[idx].text = label
        for p in hdr[idx].paragraphs:
            for r in p.runs:
                r.bold = True

    # Fill ICT answers in rows of 3 per row
    n = len(ICT_QUIZ)
    for i in range(0, n, 3):
        row = table.add_row().cells
        for j in range(3):
            if i + j < n:
                row[j*2].text = str(i + j + 1)
                row[j*2+1].text = ICT_QUIZ[i+j]["answer"]

    doc.add_paragraph()

    # C Answer Table
    doc.add_heading("C Programming — Answer Key", level=2)
    table2 = doc.add_table(rows=1, cols=6)
    table2.style = "Light Grid Accent 1"
    table2.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr2 = table2.rows[0].cells
    for idx, label in enumerate(["Q.No", "Answer", "Q.No", "Answer", "Q.No", "Answer"]):
        hdr2[idx].text = label
        for p in hdr2[idx].paragraphs:
            for r in p.runs:
                r.bold = True

    n2 = len(C_PROG_QUIZ)
    for i in range(0, n2, 3):
        row = table2.add_row().cells
        for j in range(3):
            if i + j < n2:
                row[j*2].text = str(i + j + 1)
                row[j*2+1].text = C_PROG_QUIZ[i+j]["answer"]

    # ---- Save ----
    filename = "ICT_C_Programming_Quiz_Bank.docx"
    doc.save(filename)
    print(f"✅ DOCX file created: {filename}")
    print(f"   ICT Questions: {len(ICT_QUIZ)}")
    print(f"   C Programming Questions: {len(C_PROG_QUIZ)}")
    print(f"   Total Questions: {len(ICT_QUIZ) + len(C_PROG_QUIZ)}")


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    try:
        build_docx()
    except ImportError:
        print("❌ Missing library. Install with:")
        print("   pip install python-docx")