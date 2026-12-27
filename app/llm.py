import os
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model
from langchain_community.retrievers import BM25Retriever

class Reply(BaseModel):
    problem: Optional[str] = None
    landmark: Optional[str] = None
    slot: Optional[Literal["10-12", "12-2", "2-4", "4-6"]] = None
    tentative: bool = Field(False, description="customer is unsure about the time (maybe, sometime)")
    not_home: bool = Field(False, description="customer will not be available")
    urgent: bool = Field(False, description="fire, smoke, burning smell, shock, gas leak")
    do_not_call: bool = False
    question: Optional[str] = Field(None, description="customer's question, translated to English")

def model():
    return init_chat_model(os.environ["MODEL"], temperature=0)

def extract(text):
    return model().with_structured_output(Reply).invoke(
        "Extract fields from this customer reply (Hindi, English or mixed). "
        "Do not guess missing values. 'After lunch' means slot 2-4.\nReply: " + text)

def answer(question):
    lines = [l for l in open("faq.txt", encoding="utf-8").read().splitlines() if l]
    docs = BM25Retriever.from_texts(lines, k=3).invoke(question)
    context = "\n".join(d.page_content for d in docs)
    return model().invoke(
        "Answer only from the context. If the exact answer is not there, reply UNKNOWN.\n"
        f"Context:\n{context}\nQuestion: {question}").text
