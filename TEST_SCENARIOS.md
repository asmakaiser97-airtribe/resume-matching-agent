Test Scenarios: AI Resume Matching Agent

This document captures 6 end-to-end conversational test flows executed against the live LangGraph + ChromaDB Resume Matching Agent (matching_agent.py), verifying multi-round screening, side-by-side comparison, ranking explainability, iterative requirement refinement, borderline candidate improvement advice, and targeted screening interview question generation.

Scenario 1: Initial Job Description Screening (Multi-Round Pipeline)

User Prompt:
Java Backend developer with python
Execution Trace:
text
[Step 1/5] Parsing Job Description...
[Step 2/5] Extracting must-have & nice-to-have requirements...
[Step 3/5] Round 1 Screening: Searching ChromaDB for top 10 resumes...
[Step 4/5] Round 2 & 3 Screening: Deep analysis & ranking candidates...
[Step 5/5] Generating final explainable report...
Use code with caution.
Actual Agent Output Summary:
• Ranked Summary Table:

Rank	Candidate ID	Name	Match Score	Decision
1
	C04	Arjun Menon	85.0	Strong Hire
2
	C02	John Doe	80.0	Strong Hire
3
	C01	Aisha Rahman	75.0	Hire
4
	C03	Priya Sharma	75.0	Hire
5
	C05	Kavya Reddy	60.0	Borderline
6
	C07	Zara Khan	55.0	No-Hire
7
	C08	Daniel Kim	55.0	No-Hire
8
	C06	Hana Suzuki	50.0	No-Hire
9
	C09	Sarah Lee	50.0	No-Hire
10
	C10	Fatima Ali	45.0	No-Hire

• Explainability & Borderline Coaching:
	• Highlighted Arjun Menon (C04) at Rank 1 (85.0, Strong Hire) for 5 years of Java, Spring Boot, and microservices experience.
	• Flagged Kavya Reddy (C05) as Borderline (60.0) with specific improvement suggestions: gain Java backend development experience and focus on building REST APIs.
	• Saved report automatically to output/latest_match_report.md and paused at HumanFeedbackLoop.

Scenario 2: Side-by-Side Candidate Comparison

User Prompt:
Compare the top 3 matches side by side
Execution Trace:
text
[Router] Intent classified as: qa_tool
[QA] Generating answer from candidate shortlist...
Use code with caution.
Actual Agent Output:

Criteria	Arjun Menon (C04)	John Doe (C02)	Aisha Rahman (C01)
Match Score
	85.0	80.0	75.0
Current Rank
	1	2	3
Decision
	Strong Hire	Strong Hire	Hire
Java Experience
	5 years in backend development	Not specified	Not specified
Python Experience
	Limited experience	3 years in backend development	3 years in backend development
Backend Frameworks
	Spring Boot, microservices	Django, REST APIs	Django, REST APIs
Collaboration Skills
	Strong collaboration skills	Familiarity with Git and Docker	Strong collaboration skills
Gaps
	Limited experience in Python	None	No mention of Java experience
Reasoning
	Extensive Java experience but lacks Python	Meets all must-have skills	Solid Python experience but lacks Java


Scenario 3: Ranking Explainability ("Why did X rank higher than Y?")

User Prompt:
Why did John Doe rank higher than Aisha Rahman even though Aisha Rahman knows Java?
Execution Trace:
text
[Router] Intent classified as: qa_tool
[QA] Generating answer from candidate shortlist...
Use code with caution.
Actual Agent Output Summary:
• Inspected the stored evaluation records in AgentState["shortlist"] and clarified the exact score drivers:

Candidate	Match Score	Must-Have Skills Coverage	Gaps
John Doe (C02)
	80.0	Java, Python (in initial evaluation)	None
Aisha Rahman (C01)
	75.0	Python	No mention of Java

• Explained that John Doe's 3 years of Python backend development with Django, REST APIs, Git, and Docker gave him broader initial coverage (80.0 vs. 75.0), while correcting the user's premise that Aisha's resume did not actually list Java.

Scenario 4: Iterative Refinement & Mid-Conversation Re-Ranking

User Prompt:
Actually, Java is a strict must-have requirement. Re-rank the candidates and make anyone without Java a No-Hire.
Execution Trace:
text
[Router] Intent classified as: refine
[Step 2/5] Extracting must-have & nice-to-have requirements...
[Step 3/5] Round 1 Screening: Searching ChromaDB for top 10 resumes...
[Step 4/5] Round 2 & 3 Screening: Deep analysis & ranking candidates...
[Step 5/5] Generating final explainable report...
Use code with caution.
Actual Agent Output Summary:
• Updated Ranked Table:

Rank	Candidate ID	Name	Match Score	Decision
1
	C04	Arjun Menon	95.0	Strong Hire
2
	C01	Aisha Rahman	70.0	No-Hire
3
	C02	John Doe	70.0	No-Hire
4
	C03	Priya Sharma	70.0	No-Hire
5
	C05	Kavya Reddy	70.0	No-Hire
6
	C06	Hana Suzuki	70.0	No-Hire
7
	C07	Zara Khan	70.0	No-Hire
8
	C08	Daniel Kim	70.0	No-Hire
9
	C09	Sarah Lee	70.0	No-Hire
10
	C10	Fatima Ali	70.0	No-Hire

• Ranking Shift Explanation:
	• Arjun Menon (C04) rose in score from 85.0 to 95.0 (Strong Hire) as the sole candidate meeting the strict Java backend requirement.
	• John Doe (C02) and Aisha Rahman (C01) were reclassified from Strong Hire / Hire to No-Hire (70.0) due to missing Java experience, with Aisha shifting from Rank 3 to Rank 2 and John from Rank 2 to Rank 3.

Scenario 5: Actionable Improvement Suggestions for Rejected / Borderline Candidates

User Prompt:
What does John Doe need to improve to become a strong hire for this backend role?
Execution Trace:
text
[Router] Intent classified as: qa_tool
[QA] Generating answer from candidate shortlist...
Use code with caution.
Actual Agent Output Summary:
• Identified John Doe's primary gap (lack of Java backend experience) after the strict Java filter was applied.
• Provided a 5-step improvement roadmap:
	1. Java Training: Enroll in core Java and Spring Boot programming courses.
	2. Hands-on Projects: Build personal or open-source Java backend microservices.
	3. Certifications: Obtain Java developer certifications to validate proficiency.
	4. Networking: Engage with Java developer communities for code reviews and best practices.
	5. Mentorship: Pair with experienced Java backend engineers.

Scenario 6: Targeted Screening Interview Question Generation & Session Exit

User Prompts:
Generate 5 screening interview questions for Aisha Rahman
exit
Execution Trace:
text
[Router] Intent classified as: qa_tool
[QA] Generating answer from candidate shortlist...
...
Follow-up (compare, explain rank, refine criteria, or 'exit'):
> exit
Session ended.
Process finished with exit code 0
Use code with caution.
Actual Agent Output Summary:
Generated 5 tailored screening questions bridging Aisha Rahman's Python/Django strengths with the role's Java/microservices gaps:
1. Java Experience: Discuss any prior Java exposure or concrete plans to bridge the Java skill gap.
2. Backend Development Transition: Compare building backend services in Python/Django versus Java.
3. REST APIs: Explain RESTful API implementation patterns from past projects and how they translate to Java.
4. Microservices Architecture: Discuss any exposure to microservices alongside Python services.
5. Learning and Adaptability: Share specific resources and steps currently being taken to ramp up on Java.