
from django.core.management.base import BaseCommand
from django.db import transaction
from academics.models import Subject

# Format:
# department, semester, code, name, credits,
# subject_type, course_category, elective_group, source_status

SUBJECTS = [
    # ==================================================
    # CIVIL ENGINEERING (CVL)
    # ==================================================
    ("CVL", 1, "MAN-CVL-S1-01", "Engineering Physics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-02", "Linear Algebra & Calculus", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-03", "Basic Electrical & Electronics Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-04", "Engineering Graphics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-05", "Introduction to Programming", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-06", "IT Workshop", "1", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-07", "Engineering Physics Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-08", "Electrical & Electronics Engineering Workshop", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-09", "Computer Programming Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 1, "MAN-CVL-S1-10", "NSS/NCC/Scouts & Guides/Community Service", "0.5", "OTHER", "OTHER", "", "MANUAL"),

    ("CVL", 2, "MAN-CVL-S2-01", "Communicative English", "2", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-02", "Engineering Chemistry", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-03", "Differential Equations & Vector Calculus", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-04", "Basic Civil & Mechanical Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-05", "Engineering Mechanics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-06", "Communicative English Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-07", "Engineering Chemistry Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-08", "Engineering Workshop", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-09", "Engineering Mechanics & Building Practices Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 2, "MAN-CVL-S2-10", "Health and Wellness, Yoga and Sports", "0.5", "OTHER", "OTHER", "", "MANUAL"),

    ("CVL", 3, "MAN-CVL-S3-01", "Numerical and Statistical Methods", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-02", "Universal Human Values", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-03", "Surveying", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-04", "Strength of Materials", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-05", "Fluid Mechanics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-06", "Surveying Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-07", "Building Planning and Drawing", "2", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 3, "MAN-CVL-S3-08", "Environmental Science", "0", "OTHER", "AUDIT", "", "MANUAL"),

    ("CVL", 4, "MAN-CVL-S4-01", "Engineering Geology", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-02", "Concrete Technology", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-03", "Structural Analysis", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-04", "Hydraulics & Hydraulic Machinery", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-05", "Concrete Technology Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-06", "Engineering Geology Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-07", "Soft Skills", "2", "OTHER", "SEC", "", "MANUAL"),
    ("CVL", 4, "MAN-CVL-S4-08", "Design Thinking & Innovation", "2", "OTHER", "CORE", "", "MANUAL"),

    ("CVL", 5, "MAN-CVL-S5-01", "Water Resources Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-02", "Design of Reinforced Concrete Structures", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-03", "Geotechnical Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-04", "Introduction to Quantum Technologies and Applications", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-05", "Pre-stressed Concrete", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-06", "Air Pollution and Control", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-07", "Environmental Impact Assessment", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-08", "Geotechnical Engineering Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-09", "Fluid Mechanics Hydraulic Machines Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-10", "Estimation, Specifications, Costing & Valuation", "2", "OTHER", "SEC", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-11", "Tinkering Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 5, "MAN-CVL-S5-12", "Community Service Internship Evaluation", "2", "OTHER", "INTERNSHIP", "", "MANUAL"),

    ("CVL", 6, "MAN-CVL-S6-01", "Design of Steel Structures", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-02", "Highway Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-03", "Environmental Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-04", "Design of Earthquake Resistant Structures", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-05", "Open Channel Flow", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-06", "Foundation Engineering", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-07", "Cost Effective Housing Techniques", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-08", "Watershed Management", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-09", "Advanced Structural Analysis", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-10", "Highway Engineering Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-11", "Environmental Engineering Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-12", "Building Information Modelling", "2", "OTHER", "SEC", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-13", "Technical Paper Writing & IPR", "0", "OTHER", "AUDIT", "", "MANUAL"),
    ("CVL", 6, "MAN-CVL-S6-14", "Workshop", "0", "OTHER", "CORE", "", "MANUAL"),

    ("CVL", 7, "MAN-CVL-S7-01", "Finite Element Methods", "3", "THEORY", "CORE", "", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-02", "Geo-synthetics and Reinforced Earth Structures", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-03", "Railways, Airports, Docks and Harbour Engineering", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-04", "Experimental Stress Analysis", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-05", "Ground Improvement Techniques", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-06", "Subsurface Investigation and Instrumentation", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-07", "Transportation Economics", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-08", "Skills in Civil Engineering Software", "2", "OTHER", "SEC", "", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-09", "Gender Sensitization", "0", "OTHER", "AUDIT", "", "MANUAL"),
    ("CVL", 7, "MAN-CVL-S7-10", "Evaluation of Industry Internship", "2", "OTHER", "INTERNSHIP", "", "MANUAL"),

    ("CVL", 8, "MAN-CVL-S8-01", "Internship", "4", "OTHER", "INTERNSHIP", "", "MANUAL"),
    ("CVL", 8, "MAN-CVL-S8-02", "Project", "8", "PROJECT", "PROJECT", "", "MANUAL"),

    # ==================================================
    # ELECTRICAL AND ELECTRONICS ENGINEERING (EEE)
    # ==================================================
    ("EEE", 1, "MAN-EEE-S1-01", "Communicative English", "2", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-02", "Chemistry", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-03", "Linear Algebra & Calculus", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-04", "Basic Civil & Mechanical Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-05", "Introduction to Programming", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-06", "Communicative English Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-07", "Chemistry Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-08", "Engineering Workshop", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-09", "Computer Programming Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 1, "MAN-EEE-S1-10", "Health and Wellness, Yoga and Sports", "0.5", "OTHER", "OTHER", "", "MANUAL"),

    ("EEE", 2, "MAN-EEE-S2-01", "Engineering Physics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-02", "Differential Equations & Vector Calculus", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-03", "Basic Electrical & Electronics Engineering", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-04", "Engineering Graphics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-05", "IT Workshop", "1", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-06", "Electrical Circuit Analysis-I", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-07", "Engineering Physics Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-08", "Electrical & Electronics Engineering Workshop", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-09", "Electrical Circuit Analysis-I Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 2, "MAN-EEE-S2-10", "NSS/NCC/Scouts & Guides/Community Service", "0.5", "OTHER", "OTHER", "", "MANUAL"),

    ("EEE", 3, "MAN-EEE-S3-01", "Complex Variables & Numerical Methods", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-02", "Universal Human Values", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-03", "Electromagnetic Field Theory", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-04", "Electrical Circuit Analysis-II", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-05", "DC Machines & Transformers", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-06", "Electrical Circuit Analysis-II and Simulation Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-07", "DC Machines & Transformers Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-08", "Data Structures", "2", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 3, "MAN-EEE-S3-09", "Environmental Science", "0", "OTHER", "AUDIT", "", "MANUAL"),

    ("EEE", 4, "MAN-EEE-S4-01", "Analog Circuits", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-02", "Power Systems-I", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-03", "Induction and Synchronous Machines", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-04", "Control Systems", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-05", "Induction and Synchronous Machines Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-06", "Control Systems Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-07", "Python Programming", "2", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 4, "MAN-EEE-S4-08", "Design Thinking & Innovation", "2", "OTHER", "CORE", "", "MANUAL"),

    ("EEE", 5, "MAN-EEE-S5-01", "Power Electronics", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-02", "Digital Circuits", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-03", "Power Systems-II", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-04", "Introduction to Quantum Technologies and Applications", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-05", "Signals and Systems", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-06", "Electrical Safety and Risk Management", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-07", "Utilization of Electrical Energy", "3", "THEORY", "PE", "PE-I", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-08", "Power Electronics Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-09", "Analog and Digital Circuits Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-10", "Soft Skills", "2", "OTHER", "SEC", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-11", "Tinkering Lab", "1", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 5, "MAN-EEE-S5-12", "Evaluation of Community Service Internship", "2", "OTHER", "INTERNSHIP", "", "MANUAL"),

    ("EEE", 6, "MAN-EEE-S6-01", "Electrical Measurements and Instrumentation", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-02", "Microprocessors and Microcontrollers", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-03", "Power System Analysis", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-04", "AI & ML for Electrical Engineers", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-05", "Programmable Logic Controllers", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-06", "Switchgear and Protection", "3", "THEORY", "PE", "PE-II", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-07", "Communication Systems", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-08", "Electric Drives", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-09", "Renewable and Distributed Energy Technologies", "3", "THEORY", "PE", "PE-III", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-10", "Electrical Measurements and Instrumentation Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-11", "Microprocessors and Microcontrollers Lab", "1.5", "LAB", "CORE", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-12", "Applications of Soft Computing Tools in Electrical Engineering", "2", "OTHER", "SEC", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-13", "Technical Paper Writing & IPR", "0", "OTHER", "AUDIT", "", "MANUAL"),
    ("EEE", 6, "MAN-EEE-S6-14", "Workshop", "0", "OTHER", "CORE", "", "MANUAL"),

    ("EEE", 7, "MAN-EEE-S7-01", "Power System Operation and Control", "3", "THEORY", "CORE", "", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-02", "Digital Signal Processing", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-03", "Electric Vehicle Technology", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-04", "HVDC and FACTS", "3", "THEORY", "PE", "PE-IV", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-05", "Modern Control Theory", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-06", "Switched Mode Power Conversion", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-07", "Electrical Distribution System", "3", "THEORY", "PE", "PE-V", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-08", "Power Systems and Simulation Lab", "2", "LAB", "SEC", "", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-09", "Gender Sensitization", "0", "OTHER", "AUDIT", "", "MANUAL"),
    ("EEE", 7, "MAN-EEE-S7-10", "Evaluation of Industry Internship", "2", "OTHER", "INTERNSHIP", "", "MANUAL"),
    ("EEE", 8, "MAN-EEE-S8-01", "Internship", "4", "OTHER", "INTERNSHIP", "", "MANUAL"),
    ("EEE", 8, "MAN-EEE-S8-02", "Project", "8", "PROJECT", "PROJECT", "", "MANUAL"),
]

# ==================================================
# MANUALLY PREPARED SUBJECTS
# CSE, ECE, MEC AND CHE
# ==================================================

MANUAL_SUBJECTS = []

def add_manual(department, semester, subjects):
    for number, item in enumerate(subjects, start=1):
        name, credits, subject_type, category, group = item
        MANUAL_SUBJECTS.append((
            department,
            semester,
            f"MAN-{department}-S{semester}-{number:02d}",
            name,
            str(credits),
            subject_type,
            category,
            group,
            "MANUAL",
        ))

# ---------------- CSE ----------------

CSE = {
    1: [
        ("Introduction to Computer Science", 3, "THEORY", "CORE", ""),
        ("Programming in C", 3, "THEORY", "CORE", ""),
        ("Mathematics for Computing", 3, "THEORY", "CORE", ""),
        ("Programming Lab", 1.5, "LAB", "CORE", ""),
        ("Computer Fundamentals Lab", 1, "LAB", "CORE", ""),
    ],
    2: [
        ("Data Structures", 3, "THEORY", "CORE", ""),
        ("Digital Logic Design", 3, "THEORY", "CORE", ""),
        ("Discrete Mathematics", 3, "THEORY", "CORE", ""),
        ("Data Structures Lab", 1.5, "LAB", "CORE", ""),
        ("Digital Logic Lab", 1, "LAB", "CORE", ""),
    ],
    3: [
        ("Object Oriented Programming", 3, "THEORY", "CORE", ""),
        ("Database Management Systems", 3, "THEORY", "CORE", ""),
        ("Computer Organization", 3, "THEORY", "CORE", ""),
        ("Operating Systems", 3, "THEORY", "CORE", ""),
        ("OOP and DBMS Lab", 1.5, "LAB", "CORE", ""),
    ],
    4: [
        ("Computer Networks", 3, "THEORY", "CORE", ""),
        ("Design and Analysis of Algorithms", 3, "THEORY", "CORE", ""),
        ("Software Engineering", 3, "THEORY", "CORE", ""),
        ("Web Technologies", 3, "THEORY", "CORE", ""),
        ("Networks and Web Technologies Lab", 1.5, "LAB", "CORE", ""),
        ("Community Service Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    5: [
        ("Artificial Intelligence", 3, "THEORY", "CORE", ""),
        ("Compiler Design", 3, "THEORY", "CORE", ""),
        ("Theory of Computation", 3, "THEORY", "CORE", ""),
        ("Professional Elective I - Option A", 3, "THEORY", "PE", "PE-I"),
        ("Professional Elective I - Option B", 3, "THEORY", "PE", "PE-I"),
        ("AI Laboratory", 1.5, "LAB", "CORE", ""),
        ("Full Stack Development Lab", 2, "LAB", "CORE", ""),
    ],
    6: [
        ("Machine Learning", 3, "THEORY", "CORE", ""),
        ("Cloud Computing", 3, "THEORY", "CORE", ""),
        ("Cryptography and Network Security", 3, "THEORY", "CORE", ""),
        ("Professional Elective II - Option A", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective II - Option B", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective III - Option A", 3, "THEORY", "PE", "PE-III"),
        ("Professional Elective III - Option B", 3, "THEORY", "PE", "PE-III"),
        ("Machine Learning Lab", 1.5, "LAB", "CORE", ""),
        ("Industry Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    7: [
        ("Deep Learning", 3, "THEORY", "CORE", ""),
        ("Software Architecture", 3, "THEORY", "PE", "PE-IV"),
        ("Blockchain Technology", 3, "THEORY", "PE", "PE-IV"),
        ("Cyber Physical Systems", 3, "THEORY", "PE", "PE-V"),
        ("Computer Vision", 3, "THEORY", "PE", "PE-V"),
        ("Prompt Engineering", 2, "THEORY", "SEC", ""),
        ("Major Project Phase I", 2, "PROJECT", "PROJECT", ""),
        ("Industry Internship Evaluation", 2, "OTHER", "INTERNSHIP", ""),
    ],
    8: [
        ("Major Project Phase II", 8, "PROJECT", "PROJECT", ""),
        ("Internship", 4, "OTHER", "INTERNSHIP", ""),
    ],
}

# ---------------- ECE ----------------

ECE = {
    1: [
        ("Engineering Mathematics", 3, "THEORY", "CORE", ""),
        ("Basic Electrical and Electronics Engineering", 3, "THEORY", "CORE", ""),
        ("Engineering Physics", 3, "THEORY", "CORE", ""),
        ("Basic Electronics Lab", 1.5, "LAB", "CORE", ""),
        ("Programming Lab", 1.5, "LAB", "CORE", ""),
    ],
    2: [
        ("Engineering Mathematics II", 3, "THEORY", "CORE", ""),
        ("Electronic Devices and Circuits", 3, "THEORY", "CORE", ""),
        ("Network Analysis", 3, "THEORY", "CORE", ""),
        ("Electronic Devices Lab", 1.5, "LAB", "CORE", ""),
        ("Engineering Graphics", 3, "THEORY", "CORE", ""),
    ],
    3: [
        ("Analog Electronic Circuits", 3, "THEORY", "CORE", ""),
        ("Signals and Systems", 3, "THEORY", "CORE", ""),
        ("Electromagnetic Waves", 3, "THEORY", "CORE", ""),
        ("Digital Electronics", 3, "THEORY", "CORE", ""),
        ("Analog Circuits Lab", 1.5, "LAB", "CORE", ""),
    ],
    4: [
        ("Analog and Digital Communication", 3, "THEORY", "CORE", ""),
        ("Linear Integrated Circuits", 3, "THEORY", "CORE", ""),
        ("Control Systems", 3, "THEORY", "CORE", ""),
        ("Microprocessors", 3, "THEORY", "CORE", ""),
        ("Communication Systems Lab", 1.5, "LAB", "CORE", ""),
        ("Community Service Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    5: [
        ("Antennas and Wave Propagation", 3, "THEORY", "CORE", ""),
        ("Microprocessors and Microcontrollers", 3, "THEORY", "CORE", ""),
        ("Analog and Digital IC Applications", 3, "THEORY", "CORE", ""),
        ("Professional Elective I - Option A", 3, "THEORY", "PE", "PE-I"),
        ("Professional Elective I - Option B", 3, "THEORY", "PE", "PE-I"),
        ("Microprocessor Lab", 1.5, "LAB", "CORE", ""),
        ("PCB Design and Prototyping", 2, "LAB", "CORE", ""),
    ],
    6: [
        ("Digital Signal Processing", 3, "THEORY", "CORE", ""),
        ("VLSI Design", 3, "THEORY", "CORE", ""),
        ("Microwave Engineering", 3, "THEORY", "CORE", ""),
        ("Professional Elective II - Option A", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective II - Option B", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective III - Option A", 3, "THEORY", "PE", "PE-III"),
        ("Professional Elective III - Option B", 3, "THEORY", "PE", "PE-III"),
        ("VLSI Lab", 1.5, "LAB", "CORE", ""),
        ("Industry Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    7: [
        ("Data Communications and Networking", 3, "THEORY", "CORE", ""),
        ("Radar Engineering", 3, "THEORY", "PE", "PE-IV"),
        ("Wireless Sensor Networks", 3, "THEORY", "PE", "PE-V"),
        ("5G Communications", 3, "THEORY", "PE", "PE-V"),
        ("System Design Tools", 2, "LAB", "SEC", ""),
        ("Major Project Phase I", 2, "PROJECT", "PROJECT", ""),
        ("Industry Internship Evaluation", 2, "OTHER", "INTERNSHIP", ""),
    ],
    8: [
        ("Major Project Phase II", 8, "PROJECT", "PROJECT", ""),
        ("Internship", 4, "OTHER", "INTERNSHIP", ""),
    ],
}

# ---------------- MEC ----------------

MEC = {
    1: [
        ("Engineering Mathematics", 3, "THEORY", "CORE", ""),
        ("Engineering Physics", 3, "THEORY", "CORE", ""),
        ("Basic Electrical Engineering", 3, "THEORY", "CORE", ""),
        ("Engineering Graphics", 3, "THEORY", "CORE", ""),
        ("Workshop Practice", 1.5, "LAB", "CORE", ""),
    ],
    2: [
        ("Engineering Chemistry", 3, "THEORY", "CORE", ""),
        ("Engineering Mechanics", 3, "THEORY", "CORE", ""),
        ("Basic Civil and Mechanical Engineering", 3, "THEORY", "CORE", ""),
        ("Engineering Mechanics Lab", 1.5, "LAB", "CORE", ""),
        ("Chemistry Lab", 1, "LAB", "CORE", ""),
    ],
    3: [
        ("Engineering Thermodynamics", 3, "THEORY", "CORE", ""),
        ("Material Science and Metallurgy", 3, "THEORY", "CORE", ""),
        ("Mechanics of Solids", 3, "THEORY", "CORE", ""),
        ("Manufacturing Processes", 3, "THEORY", "CORE", ""),
        ("Material Testing Lab", 1.5, "LAB", "CORE", ""),
    ],
    4: [
        ("Fluid Mechanics and Hydraulic Machines", 3, "THEORY", "CORE", ""),
        ("Kinematics of Machinery", 3, "THEORY", "CORE", ""),
        ("Thermal Engineering", 3, "THEORY", "CORE", ""),
        ("Manufacturing Technology", 3, "THEORY", "CORE", ""),
        ("Fluid Mechanics Lab", 1.5, "LAB", "CORE", ""),
        ("Community Service Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    5: [
        ("Design of Machine Elements", 3, "THEORY", "CORE", ""),
        ("Heat Transfer", 3, "THEORY", "CORE", ""),
        ("Internal Combustion Engines", 3, "THEORY", "CORE", ""),
        ("Professional Elective I - Option A", 3, "THEORY", "PE", "PE-I"),
        ("Professional Elective I - Option B", 3, "THEORY", "PE", "PE-I"),
        ("Thermal Engineering Lab", 1.5, "LAB", "CORE", ""),
        ("CAD and CAM Lab", 1.5, "LAB", "CORE", ""),
    ],
    6: [
        ("Refrigeration and Air Conditioning", 3, "THEORY", "CORE", ""),
        ("Dynamics of Machinery", 3, "THEORY", "CORE", ""),
        ("Operations Research", 3, "THEORY", "CORE", ""),
        ("Professional Elective II - Option A", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective II - Option B", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective III - Option A", 3, "THEORY", "PE", "PE-III"),
        ("Professional Elective III - Option B", 3, "THEORY", "PE", "PE-III"),
        ("Manufacturing Lab", 1.5, "LAB", "CORE", ""),
        ("Industry Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    7: [
        ("AI and Machine Learning for Mechanical Engineering", 3, "THEORY", "CORE", ""),
        ("Mechanical Vibrations", 3, "THEORY", "PE", "PE-IV"),
        ("Finite Element Methods", 3, "THEORY", "PE", "PE-IV"),
        ("Mechatronics and MEMS", 3, "THEORY", "PE", "PE-V"),
        ("Smart Manufacturing", 3, "THEORY", "PE", "PE-V"),
        ("Introduction to Drone Technology", 2, "THEORY", "SEC", ""),
        ("Major Project Phase I", 2, "PROJECT", "PROJECT", ""),
        ("Industry Internship Evaluation", 2, "OTHER", "INTERNSHIP", ""),
    ],
    8: [
        ("Major Project Phase II", 8, "PROJECT", "PROJECT", ""),
        ("Internship", 4, "OTHER", "INTERNSHIP", ""),
    ],
}

# ---------------- CHE ----------------

CHE = {
    1: [
        ("Engineering Mathematics I", 3, "THEORY", "CORE", ""),
        ("Engineering Chemistry", 3, "THEORY", "CORE", ""),
        ("Basic Chemical Engineering", 3, "THEORY", "CORE", ""),
        ("Engineering Physics", 3, "THEORY", "CORE", ""),
        ("Chemistry Lab", 1, "LAB", "CORE", ""),
    ],
    2: [
        ("Engineering Mathematics II", 3, "THEORY", "CORE", ""),
        ("Engineering Mechanics", 3, "THEORY", "CORE", ""),
        ("Material Science", 3, "THEORY", "CORE", ""),
        ("Fluid Mechanics", 3, "THEORY", "CORE", ""),
        ("Engineering Workshop", 1.5, "LAB", "CORE", ""),
    ],
    3: [
        ("Chemical Process Calculations", 3, "THEORY", "CORE", ""),
        ("Chemical Engineering Thermodynamics", 3, "THEORY", "CORE", ""),
        ("Mechanical Operations", 3, "THEORY", "CORE", ""),
        ("Heat Transfer", 3, "THEORY", "CORE", ""),
        ("Mechanical Operations Lab", 1.5, "LAB", "CORE", ""),
    ],
    4: [
        ("Mass Transfer Operations", 3, "THEORY", "CORE", ""),
        ("Chemical Reaction Engineering", 3, "THEORY", "CORE", ""),
        ("Process Instrumentation", 3, "THEORY", "CORE", ""),
        ("Momentum Transfer", 3, "THEORY", "CORE", ""),
        ("Heat Transfer Lab", 1.5, "LAB", "CORE", ""),
        ("Community Service Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    5: [
        ("Process Equipment Design", 3, "THEORY", "CORE", ""),
        ("Separation Processes", 3, "THEORY", "CORE", ""),
        ("Chemical Process Technology", 3, "THEORY", "CORE", ""),
        ("Professional Elective I - Option A", 3, "THEORY", "PE", "PE-I"),
        ("Professional Elective I - Option B", 3, "THEORY", "PE", "PE-I"),
        ("Mass Transfer Lab", 1.5, "LAB", "CORE", ""),
        ("Process Simulation Lab", 1.5, "LAB", "CORE", ""),
    ],
    6: [
        ("Process Dynamics and Control", 3, "THEORY", "CORE", ""),
        ("Petroleum Refining Technology", 3, "THEORY", "CORE", ""),
        ("Environmental Engineering", 3, "THEORY", "CORE", ""),
        ("Professional Elective II - Option A", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective II - Option B", 3, "THEORY", "PE", "PE-II"),
        ("Professional Elective III - Option A", 3, "THEORY", "PE", "PE-III"),
        ("Professional Elective III - Option B", 3, "THEORY", "PE", "PE-III"),
        ("Control Systems Lab", 1.5, "LAB", "CORE", ""),
        ("Industry Internship", 2, "OTHER", "INTERNSHIP", ""),
    ],
    7: [
        ("Plant Design and Economics", 3, "THEORY", "CORE", ""),
        ("Biochemical Engineering", 3, "THEORY", "PE", "PE-IV"),
        ("Polymer Technology", 3, "THEORY", "PE", "PE-IV"),
        ("Renewable Energy Processes", 3, "THEORY", "PE", "PE-V"),
        ("Process Safety and Risk Management", 3, "THEORY", "PE", "PE-V"),
        ("Process Optimization", 2, "THEORY", "SEC", ""),
        ("Major Project Phase I", 2, "PROJECT", "PROJECT", ""),
        ("Industry Internship Evaluation", 2, "OTHER", "INTERNSHIP", ""),
    ],
    8: [
        ("Major Project Phase II", 8, "PROJECT", "PROJECT", ""),
        ("Industrial Internship", 4, "OTHER", "INTERNSHIP", ""),
    ],
}

# Add manually prepared departments to the dataset.
for department, semesters in [
    ("CSE", CSE),
    ("ECE", ECE),
    ("MEC", MEC),
    ("CHE", CHE),
]:
    for semester, subjects in semesters.items():
        add_manual(department, semester, subjects)

ALL_SUBJECTS = SUBJECTS + MANUAL_SUBJECTS


class Command(BaseCommand):
    help = "Import subjects for all six departments."

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        for row in ALL_SUBJECTS:
            (
                department,
                semester,
                code,
                name,
                credits,
                subject_type,
                category,
                elective_group,
                source_status,
            ) = row

            _, created = Subject.objects.update_or_create(
                department=department,
                regulation="R23",
                semester=semester,
                subject_code=code,
                defaults={
                    "subject_name": name,
                    "credits": credits,
                    "subject_type": subject_type,
                    "course_category": category,
                    "elective_group": elective_group,
                    "source_status": source_status,
                    "is_active": True,
                },
            )

            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Import completed successfully.\n"
                f"Created: {created_count}\n"
                f"Updated: {updated_count}\n"
                f"Total dataset rows: {len(ALL_SUBJECTS)}\n"
                f"Manual dataset rows: {len(MANUAL_SUBJECTS) + len(SUBJECTS)}"
            )
        )
