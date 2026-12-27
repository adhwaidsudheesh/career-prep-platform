from app.models.schemas import InterviewQuestion, MissingSkill, ParsedJD, ParsedResume


class InterviewService:
    def generate(
        self,
        resume: ParsedResume,
        jd: ParsedJD,
        missing_skills: list[MissingSkill],
        target_count: int = 10,
    ) -> list[InterviewQuestion]:
        questions: list[InterviewQuestion] = []

        # 1. Technical questions per JD skill (up to 3)
        for skill in (jd.required_skills[:3] or jd.tools_technologies[:3] or ["Python", "SQL"]):
            questions.append(
                InterviewQuestion(
                    category="technical",
                    difficulty="medium",
                    question=f"How have you applied {skill} to solve a real engineering or data problem?",
                    why_asked=f"The role emphasizes {skill}, and the interviewer will check practical depth.",
                    concepts_to_study=[skill, "tradeoffs", "debugging", "edge cases"],
                    expected_answer_points=[
                        "Specific problem you solved",
                        f"How you used {skill} and key tradeoffs",
                        "Concrete result or lesson learned",
                    ],
                )
            )

        # 2. Project questions from the resume (up to 2)
        project_candidates = [p for p in resume.projects if len(p) >= 28][:2]
        if project_candidates:
            for project in project_candidates:
                questions.append(
                    InterviewQuestion(
                        category="project",
                        difficulty="medium",
                        question=f"Your resume mentions: '{project[:110]}'. What design choices did you make and what would you improve?",
                        why_asked="Resume-based questions confirm hands-on ownership behind listed projects.",
                        concepts_to_study=["architecture", "evaluation metrics", "failure cases"],
                        expected_answer_points=[
                            "Problem context and goal",
                            "Your personal contribution and design choices",
                            "Measurable outcome or honest limitation",
                        ],
                    )
                )
        else:
            questions.append(
                InterviewQuestion(
                    category="project",
                    difficulty="easy",
                    question="Walk me through the technical project you are most proud of and why you structured it the way you did.",
                    why_asked="Project walkthroughs show engineering judgment even without full-time experience.",
                    concepts_to_study=["architecture", "testing", "tradeoffs"],
                    expected_answer_points=[
                        "Project context and goal",
                        "Architecture and tools chosen",
                        "What worked well and one thing you would improve",
                    ],
                )
            )

        # 3. Skill-gap questions (up to 2)
        for missing in missing_skills[:2]:
            questions.append(
                InterviewQuestion(
                    category="skill-gap",
                    difficulty="hard",
                    question=f"If asked to work with {missing.skill} on this team, how would you get productive in your first two weeks?",
                    why_asked="The gap check found limited resume evidence for this JD skill.",
                    concepts_to_study=[missing.skill, "fundamentals", "small hands-on build"],
                    expected_answer_points=[
                        "Honest acknowledgment of the gap",
                        "Structured learning plan using docs and a small build",
                        "Comparable skill or concept you already know",
                    ],
                )
            )

        # 4. Behavioral questions (2)
        questions.extend([
            InterviewQuestion(
                category="behavioral",
                difficulty="easy",
                question="Tell me about a time you learned a new technology or debugged an unfamiliar issue under time pressure.",
                why_asked="Evaluates adaptability, debugging habits, and calm communication.",
                concepts_to_study=["STAR method", "root-cause debugging"],
                expected_answer_points=["Situation and constraint", "Action you took step by step", "Result and takeaway"],
            ),
            InterviewQuestion(
                category="behavioral",
                difficulty="medium",
                question="Describe a disagreement or tradeoff decision in a team project. How did you handle it and what happened?",
                why_asked="Checks collaboration, ownership, and willingness to hear feedback.",
                concepts_to_study=["STAR method", "active listening", "tradeoff communication"],
                expected_answer_points=["Situation and differing views", "How you communicated and evaluated options", "Final outcome"],
            ),
        ])

        # 5. Role-specific questions to hit exact target_count (10)
        role_title = jd.job_title or "this role"
        role_bank = [
            InterviewQuestion(
                category="role-specific",
                difficulty="medium",
                question=f"What interests you about {role_title}, and how does your background map to its day-to-day responsibilities?",
                why_asked="Checks genuine motivation and clarity about the role.",
                concepts_to_study=["JD responsibilities", "relevant evidence"],
                expected_answer_points=["Role-specific motivation", "Two matching skills or projects", "One area you want to grow into"],
            ),
            InterviewQuestion(
                category="technical",
                difficulty="medium",
                question="How do you test and verify that a feature, model, or data pipeline actually works before sharing it?",
                why_asked="Separates careful engineers from happy-path builders.",
                concepts_to_study=["unit testing", "edge cases", "validation", "monitoring"],
                expected_answer_points=["Automated checks or baseline tests", "Handling bad inputs or drift", "How you verify outcomes"],
            ),
            InterviewQuestion(
                category="role-specific",
                difficulty="hard",
                question="Suppose a production issue or wrong output is reported on something you built. Walk through how you investigate and communicate it.",
                why_asked="Tests incident composure, debugging discipline, and honest reporting.",
                concepts_to_study=["logs", "reproduction", "root cause", "communication"],
                expected_answer_points=["Reproduce and isolate the issue", "Fix and prevent regression", "Clear status update to teammates"],
            ),
        ]
        for extra in role_bank:
            if len(questions) >= target_count:
                break
            questions.append(extra)

        return questions[:target_count]
