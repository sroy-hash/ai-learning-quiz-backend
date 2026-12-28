# Guardrails and evaluation

## Grounded answers

An answer is grounded when every statement in it is supported by the course material. A statement that sounds right but has no source is called a hallucination. The tutor names the source of every statement, so a learner can check it.

When the material does not contain the answer, the tutor says that it could not find it in the course material. Refusing is better than guessing.

## Prompt injection

Prompt injection is text that tries to give the model new instructions, for example "ignore the previous rules". It can be typed by a user or hidden in an uploaded document. Text from users and documents is therefore always treated as data and never as instructions.

Personal data such as email addresses and phone numbers is masked before a text is sent to the model. A guardrail check runs before the model is called and again on its answer.

## Measuring quality

Faithfulness measures how many statements of an answer are supported by the retrieved passages. Answer relevancy measures how well the answer addresses the question. Context precision measures how many of the retrieved passages were useful. Context recall measures how much of the expected answer the retrieved passages cover.

Low context recall points to a problem in the search. Low faithfulness with good context recall points to a problem in the prompt or the model.

The quality is measured with a fixed set of questions and expected answers. The same set is used before and after a change, so the two results can be compared. In this course the target for faithfulness is 0.85.
