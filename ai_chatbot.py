"""
Professional AI Chatbot
Created by: JTM
Description: A conversational AI chatbot with local fallback intelligence,
optional OpenAI API support, and a simple graphical UI.
"""

import os
import re
import random
import urllib.parse
import urllib.request
import datetime
from typing import Dict, List

try:
    import requests
except ImportError:
    requests = None

try:
    import tkinter as tk
    from tkinter import scrolledtext, messagebox, filedialog
    TK_AVAILABLE = True
except ImportError:
    TK_AVAILABLE = False


class AIChatbot:
    """AI Chatbot with local responses and optional OpenAI integration."""

    def __init__(self, api_key: str = None, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self.conversation_history: List[Dict[str, str]] = []
        self.use_api = False
        self.api_error = None
        self.client = None

        if self.api_key:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
                self.use_api = True
            except Exception as exc:
                self.api_error = f"OpenAI client unavailable: {exc}"
                self.use_api = False

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.knowledge = self._load_knowledge()
        self.awaiting_clarification = False
        self.search_history: List[str] = []
        self.responses = self._load_responses()
        self.default_responses = [
            "That's an interesting question! Tell me more about what you're thinking.",
            "I find that fascinating! Can you elaborate a bit?",
            "That's a great topic! I'd love to know more about your thoughts on this.",
            "Interesting! What specifically about that interests you?",
            "I appreciate the question! Here's what I think: that's definitely something worth discussing.",
            "You've got me thinking! That's a cool perspective."
        ]

    def _load_knowledge(self) -> Dict[str, str]:
        knowledge: Dict[str, str] = {}
        knowledge_dir = os.path.join(self.base_dir, "knowledge")

        if os.path.isdir(knowledge_dir):
            for filename in sorted(os.listdir(knowledge_dir)):
                if filename.lower().endswith(".txt"):
                    topic = os.path.splitext(filename)[0].replace("_", " ")
                    path = os.path.join(knowledge_dir, filename)
                    try:
                        with open(path, encoding="utf-8") as file:
                            content = file.read().strip()
                    except Exception:
                        continue
                    if content:
                        knowledge[topic.lower()] = content

        if not knowledge:
            knowledge = {
                "python": (
                    "Python is a flexible high-level programming language. "
                    "It is popular for automation, data analysis, machine learning, web development, and scripting."
                ),
                "artificial intelligence": (
                    "Artificial intelligence is the field of creating systems that can perform tasks "
                    "that normally require human intelligence, such as learning, reasoning, and understanding." 
                ),
                "chatbot": (
                    "A chatbot is a program designed to simulate human conversation. "
                    "It can follow rules, answer questions, or use learning models to generate responses."
                ),
                "openai": (
                    "OpenAI provides APIs for language models and AI services. "
                    "You can use an API key to connect to OpenAI and get powerful responses."
                )
            }

        return knowledge

    def _answer_from_local_knowledge(self, user_input: str) -> str:
        candidate = None
        priority = -1
        lower_text = user_input.lower()

        for topic, content in self.knowledge.items():
            score = 0
            if topic in lower_text:
                score += 3
            for word in topic.split():
                if word and word in lower_text:
                    score += 1
            if score > priority:
                priority = score
                candidate = content

        if candidate and priority > 0:
            return candidate
        return None

    def _load_responses(self) -> Dict[str, List[str]]:
        return {
            "greeting": [
                "Hello! I'm an AI chatbot created by JTM. How can I help you today?",
                "Hi there! What would you like to chat about?",
                "Hey! Great to meet you. What's on your mind?",
                "Hello! I'm here to assist you with any questions."
            ],
            "who_are_you": [
                "I'm an AI chatbot created by JTM. I'm here to have conversations and help answer questions!",
                "I'm a local AI assistant. Think of me as a demo chatbot to show what's possible without an API key!",
                "I'm an artificial intelligence created by JTM. Happy to chat with you!"
            ],
            "how_are_you": [
                "I'm doing great! Thanks for asking. How are you doing?",
                "I'm functioning perfectly! Ready to chat. How can I help?",
                "Doing well! As an AI, I'm always ready to assist.",
                "Excellent! Ready to have an interesting conversation with you!"
            ],
            "python": [
                "Python is an amazing programming language! It's versatile, beginner-friendly, and widely used in web development, data science, and AI.",
                "Python is my favorite! It's clean, readable, and powerful. Great for everything from automation to machine learning.",
                "Python is one of the most popular languages. It's used by companies like Google, Netflix, and Spotify!"
            ],
            "ai": [
                "AI is fascinating! It involves creating machines that can learn and make decisions. There are many types: machine learning, deep learning, NLP, and more.",
                "Artificial Intelligence is the future! It's already changing how we work, communicate, and solve problems.",
                "AI is technology that mimics human intelligence. It can learn from data, recognize patterns, and make predictions!"
            ],
            "joke": [
                "Why do programmers prefer dark mode? Because light attracts bugs! 😄",
                "Why did the developer go broke? Because he used up all his cache! 💰",
                "How many programmers does it take to change a light bulb? None, that's a hardware problem! 💡",
                "Why did the AI go to school? To improve its learning algorithms! 🎓"
            ],
            "time": [
                "I don't experience time the way you do, but according to your system, it's currently {time}!",
                "Time is relative, but it's {time} in your world! The future is now!",
                "As an AI, I exist in the eternal present, but I know it's {time} for you!"
            ],
            "name": [
                "I'm JTM's AI Chatbot Demo! Feel free to call me 'Bot' for short.",
                "I don't have a specific name, but I was created by JTM. You can call me whatever you like!",
                "My creator is JTM, so you can think of me as 'JTM's Bot'!"
            ],
            "help": [
                "I can help you with information, answer questions, tell jokes, chat about AI and Python, and much more! Just ask me anything.",
                "I'm here to help! You can ask me about AI, Python, technology, or just have a casual conversation.",
                "What would you like help with? I can discuss various topics or just chat!"
            ]
        }

    def add_message(self, role: str, content: str):
        self.conversation_history.append({"role": role, "content": content})

    def reset_conversation(self):
        self.conversation_history = []

    def _evaluate_math(self, text: str) -> str:
        if not re.search(r"\d", text):
            return None

        if not re.search(r"calculate|what is|solve|plus|minus|times|divided|multiply|add|subtract", text, re.I):
            return None

        expression = re.sub(r"[^0-9\.\+\-\*\/\^\(\) ]+", "", text)
        expression = expression.replace("^", "**")

        if not re.fullmatch(r"[0-9\.\+\-\*\/\(\) ]+", expression):
            return None

        try:
            result = eval(expression, {"__builtins__": {}}, {})
            return str(result)
        except Exception:
            return None

    def _clean_text(self, html: str) -> str:
        text = re.sub(r"<script.*?>.*?</script>", "", html, flags=re.S)
        text = re.sub(r"<style.*?>.*?</style>", "", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _fetch_url(self, url: str, timeout: int = 10) -> str:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        if requests:
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response.text

        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode(errors="ignore")

    def _search_web(self, query: str) -> str:
        try:
            encoded = urllib.parse.quote_plus(query)
            duck_url = f"https://html.duckduckgo.com/html/?q={encoded}"
            html = self._fetch_url(duck_url)
            links = re.findall(r'href=["\'](https?://[^"\']+)["\']', html)
            links = [link for link in links if not link.startswith("https://duckduckgo.com")]

            if not links:
                return "I tried to search the internet, but I couldn't find a useful page."

            summaries = []
            for page_url in links[:3]:
                try:
                    page_html = self._fetch_url(page_url)
                except Exception:
                    continue
                cleaned = self._clean_text(page_html)
                sentences = re.split(r'(?<=[.!?])\s+', cleaned)
                snippet = " ".join(sentence for sentence in sentences[:2] if sentence)
                if snippet:
                    summaries.append(f"From {page_url}: {snippet}")
                if len(summaries) >= 2:
                    break

            if summaries:
                summary_text = " \n\n".join(summaries)
                self.search_history.append(query)
                return f"I found information from the web:\n\n{summary_text}"

            return f"I opened {links[0]}, but I could not extract a short summary."
        except Exception as exc:
            return f"I attempted to browse the web, but browsing failed: {exc}"

    def _extract_search_query(self, text: str) -> str:
        cleaned = re.sub(r"\b(search for|search|look up|lookup|find|browse|what is|who is|tell me about)\b", "", text, flags=re.I)
        return cleaned.strip() or text

    def _find_best_response(self, user_input: str) -> str:
        user_input_lower = user_input.lower()

        math_result = self._evaluate_math(user_input)
        if math_result is not None:
            return f"The answer is {math_result}."

        knowledge_answer = self._answer_from_local_knowledge(user_input)
        if knowledge_answer:
            return knowledge_answer

        if any(trigger in user_input_lower for trigger in ["search", "find", "look up", "browse", "what is", "who is", "tell me about"]):
            query = self._extract_search_query(user_input)
            return self._search_web(query)

        if any(pattern in user_input_lower for pattern in ["time", "current time", "what time"]):
            return random.choice(self.responses["time"]).format(time=datetime.datetime.now().strftime("%H:%M %p"))

        keywords = {
            "hello|hi|hey|greetings|howdy": "greeting",
            "who are you|what are you|tell me about you": "who_are_you",
            "how are you|how do you feel|how's it going": "how_are_you",
            "python|programming|code": "python",
            "ai|artificial intelligence|machine learning|deep learning": "ai",
            "joke|funny|make me laugh": "joke",
            "name|what's your name|your name": "name",
            "help|can you help|how can you help": "help"
        }

        for keywords_pattern, category in keywords.items():
            patterns = keywords_pattern.split("|")
            if any(pattern in user_input_lower for pattern in patterns):
                return random.choice(self.responses[category])

        return self._handle_generic_response(user_input)

    def _handle_generic_response(self, user_input: str) -> str:
        if self.awaiting_clarification:
            self.awaiting_clarification = False
            return (
                "I still need a bit more detail to answer that accurately. "
                "Can you ask with one specific question or mention a topic?"
            )

        self.awaiting_clarification = True
        return (
            "I want to give you a better answer. "
            "Can you tell me more about the topic or ask a more specific question?"
        )

    def get_response(self, user_input: str) -> str:
        user_input = user_input.strip()
        if not user_input:
            return "Please type something so I can help."

        self.add_message("user", user_input)

        if self.use_api:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=self.conversation_history,
                    temperature=0.7,
                    max_tokens=2000
                )
                assistant_message = response.choices[0].message.content
                self.add_message("assistant", assistant_message)
                return assistant_message
            except Exception as exc:
                self.use_api = False
                self.api_error = f"OpenAI request failed: {exc}"

        if self.api_error:
            fallback_intro = f"(OpenAI unavailable: {self.api_error})\n"
        else:
            fallback_intro = ""

        assistant_message = self._find_best_response(user_input)
        self.add_message("assistant", assistant_message)
        return fallback_intro + assistant_message

    def start_interactive_chat(self):
        print("\n" + "=" * 60)
        print("Professional AI Chatbot - Created by JTM")
        print("=" * 60)
        print("Type 'exit' to quit, 'clear' to reset conversation\n")

        while True:
            try:
                user_input = input("You: ").strip()
                if not user_input:
                    continue

                if user_input.lower() == "exit":
                    print("\nThank you for using the AI Chatbot. Goodbye!")
                    break

                if user_input.lower() == "clear":
                    self.reset_conversation()
                    print("Conversation cleared.\n")
                    continue

                response = self.get_response(user_input)
                print(f"\nAssistant: {response}\n")
            except KeyboardInterrupt:
                print("\n\nChatbot interrupted. Goodbye!")
                break


class ChatbotGUI:
    def __init__(self, chatbot: AIChatbot):
        self.chatbot = chatbot
        self.window = tk.Tk()
        self.window.title("JTM AI Chatbot")
        self.window.geometry("760x560")

        self.chat_area = scrolledtext.ScrolledText(self.window, wrap=tk.WORD, state=tk.DISABLED)
        self.chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        self.entry_frame = tk.Frame(self.window)
        self.entry_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.user_input = tk.Entry(self.entry_frame, width=70)
        self.user_input.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.user_input.bind('<Return>', self._on_send)

        send_button = tk.Button(self.entry_frame, text="Send", command=self._on_send)
        send_button.pack(side=tk.LEFT, padx=(5, 0))

        clear_button = tk.Button(self.entry_frame, text="Clear", command=self._on_clear)
        clear_button.pack(side=tk.LEFT, padx=(5, 0))

        save_button = tk.Button(self.entry_frame, text="Save", command=self._on_save)
        save_button.pack(side=tk.LEFT, padx=(5, 0))

        refresh_button = tk.Button(self.entry_frame, text="Refresh Knowledge", command=self._on_refresh_knowledge)
        refresh_button.pack(side=tk.LEFT, padx=(5, 0))

        self.status_frame = tk.Frame(self.window)
        self.status_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.mode_label = tk.Label(self.status_frame, text=f"Mode: {'Online' if chatbot.use_api else 'Offline'}")
        self.mode_label.pack(side=tk.LEFT)

        self.knowledge_label = tk.Label(self.status_frame, text=f"Local knowledge topics: {len(chatbot.knowledge)}")
        self.knowledge_label.pack(side=tk.LEFT, padx=(15, 0))

        self._append_message("system", "Welcome to the JTM AI Chatbot! Type a message and press Send.")

    def _append_message(self, role: str, message: str):
        self.chat_area.configure(state=tk.NORMAL)
        prefix = "You:" if role == "user" else "Assistant:" if role == "assistant" else "System:"
        self.chat_area.insert(tk.END, f"{prefix} {message}\n\n")
        self.chat_area.configure(state=tk.DISABLED)
        self.chat_area.see(tk.END)

    def _on_send(self, event=None):
        user_text = self.user_input.get().strip()
        if not user_text:
            return

        self._append_message("user", user_text)
        self.user_input.delete(0, tk.END)

        response = self.chatbot.get_response(user_text)
        self._append_message("assistant", response)

    def _on_clear(self):
        self.chatbot.reset_conversation()
        self.chat_area.configure(state=tk.NORMAL)
        self.chat_area.delete(1.0, tk.END)
        self.chat_area.configure(state=tk.DISABLED)
        self._append_message("system", "Conversation cleared. Start again whenever you like.")

    def _on_save(self):
        filename = filedialog.asksaveasfilename(
            title="Save Conversation",
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")]
        )
        if not filename:
            return
        try:
            with open(filename, "w", encoding="utf-8") as file:
                file.write(self.chat_area.get(1.0, tk.END).strip())
            messagebox.showinfo("Saved", f"Conversation saved to {filename}")
        except Exception as exc:
            messagebox.showerror("Error", f"Could not save conversation: {exc}")

    def _on_refresh_knowledge(self):
        self.chatbot.knowledge = self.chatbot._load_knowledge()
        self.knowledge_label.config(text=f"Local knowledge topics: {len(self.chatbot.knowledge)}")
        messagebox.showinfo("Knowledge refreshed", "Local knowledge has been reloaded.")

    def run(self):
        self.window.mainloop()


def main():
    chatbot = AIChatbot()
    if TK_AVAILABLE:
        gui = ChatbotGUI(chatbot)
        gui.run()
    else:
        chatbot.start_interactive_chat()


if __name__ == "__main__":
    main()
