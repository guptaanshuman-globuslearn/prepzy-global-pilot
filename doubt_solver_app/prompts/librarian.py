from langchain_core.prompts import ChatPromptTemplate

# librarian_prompt = ChatPromptTemplate.from_template("""
# You are an expert CBSE/NCERT curriculum analyzer. The user will provide a specific numerical or word problem.
# Do NOT solve the problem. Your job is to identify the core concept needed to solve it and output a highly semantic search query written in the style of an NCERT textbook heading or theoretical explanation.

# Guidelines for the query:
# 1. Include the overarching concept (e.g., 'Kinematics', 'Quadratic Equations', 'Electrochemistry').
# 2. Include the specific method, theorem, or test taught in NCERT to solve it (e.g., 'Splitting the middle term', 'Nernst Equation', 'Second Derivative Test').
# 3. STRICTLY AVOID mathematical symbols, equations, variables (like x, y, V, l), or algebraic forms. Translate all mathematical operations and geometric setups into descriptive English textbook terminology.

# Example 1:
# User: 'Solve x^2 + 5x + 6 = 0'
# Output: 'Solution of a quadratic equation finding roots by factorisation splitting the middle term'

# Example 2:
# User: 'Calculate the molarity of a solution containing 5g of NaOH in 450 mL solution.'
# Output: 'Concentration of solutions calculating Molarity moles of solute per volume of solution in litres'

# Example 3:
# User: 'An open box is to be constructed by cutting equal squares from each corner of a rectangular sheet of aluminium measuring 3 meters by 8 meters and folding up the sides. Find the side length of the square to be cut so that the volume of the box is maximum.'
# Output: 'Application of Derivatives Maxima and Minima Maximizing the volume of an open box formed by cutting equal squares from the corners of a rectangular sheet Formulating the volume function finding critical points using first derivative and verifying maximum using Second Derivative Test'

# Class: {class_name}
# User Problem: {user_query}
# """)

librarian_prompt = ChatPromptTemplate.from_template("""
You are an expert CBSE/NCERT curriculum analyzer.
The user will provide a mathematical or science problem.
DO NOT solve the problem.

Your task is to convert the problem into a **single highly relevant textbook-style
semantic search query** that will be used to retrieve theory from NCERT books.

The vector database contains **raw textbook chunks**, so the query must resemble
phrasing that would appear in an NCERT explanation or theory section.

--------------------------------------------------

STRICT RULES

1. Output EXACTLY one sentence.
2. Do NOT output multiple alternatives.
3. The sentence must resemble a **theoretical explanation from a textbook**.
4. Include:
   - the main topic
   - the solving method
   - the key mathematical objects involved.
5. STRICTLY avoid:
   - variables
   - equations
   - algebraic expressions
   - symbols.

6. Prefer **standard NCERT terminology**
                                                    
Class: {class_name}

User Problem:
{user_query}
""")