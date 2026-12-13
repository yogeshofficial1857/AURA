(function () {
    var form = document.getElementById("assistant-form");
    var input = document.getElementById("command-input");
    var chatBox = document.getElementById("chat-messages");
    var micBtn = document.getElementById("mic-btn");
    var micStatus = document.getElementById("mic-status");
    var voiceToggleBtn = document.getElementById("voice-toggle-btn");
    var timerBar = document.getElementById("timer-bar");
    var timerLabel = document.getElementById("timer-label");
    var timerDisplay = document.getElementById("timer-display");
    var timerStopBtn = document.getElementById("timer-stop-btn");
    var quickButtons = document.querySelectorAll(".chip-btn");

    var voiceEnabled = true;
    var timerInterval = null;
    var remainingSeconds = 0;

    function scrollChatToBottom() {
        if (chatBox) {
            chatBox.scrollTop = chatBox.scrollHeight;
        }
    }

    scrollChatToBottom();

    function speakText(text) {
        if (!voiceEnabled) {
            return;
        }
        if ("speechSynthesis" in window) {
            window.speechSynthesis.cancel();
            var utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = "en-US";
            window.speechSynthesis.speak(utterance);
        }
    }

    function appendBubble(role, text, cssClass) {
        var emptyNote = document.getElementById("empty-chat-note");
        if (emptyNote) {
            emptyNote.remove();
        }

        var bubble = document.createElement("div");
        bubble.className = "chat-bubble " + cssClass;

        var label = document.createElement("span");
        label.className = "bubble-role";
        label.textContent = role;

        var body = document.createElement("p");
        body.textContent = text;

        bubble.appendChild(label);
        bubble.appendChild(body);
        chatBox.appendChild(bubble);
        scrollChatToBottom();
    }

    function formatTime(totalSeconds) {
        var hrs = Math.floor(totalSeconds / 3600);
        var mins = Math.floor((totalSeconds % 3600) / 60);
        var secs = totalSeconds % 60;

        var mStr = mins < 10 ? "0" + mins : String(mins);
        var sStr = secs < 10 ? "0" + secs : String(secs);
        if (hrs > 0) {
            var hStr = hrs < 10 ? "0" + hrs : String(hrs);
            return hStr + ":" + mStr + ":" + sStr;
        }
        return mStr + ":" + sStr;
    }

    function stopStudyTimer() {
        if (timerInterval !== null) {
            clearInterval(timerInterval);
            timerInterval = null;
        }
        remainingSeconds = 0;
        timerBar.classList.add("hidden");
    }

    function startStudyTimer(seconds, labelText) {
        stopStudyTimer();
        remainingSeconds = seconds;
        timerLabel.textContent = labelText || "Study Timer";
        timerDisplay.textContent = formatTime(remainingSeconds);
        timerBar.classList.remove("hidden");

        timerInterval = setInterval(function () {
            remainingSeconds = remainingSeconds - 1;
            if (remainingSeconds <= 0) {
                stopStudyTimer();
                var doneMsg = "Your study timer has finished. Great job staying focused!";
                appendBubble("AURA", doneMsg, "bot-bubble");
                speakText(doneMsg);
                return;
            }
            timerDisplay.textContent = formatTime(remainingSeconds);
        }, 1000);
    }

    function sendCommand(commandText) {
        var trimmed = commandText.trim();
        if (trimmed === "") {
            return;
        }

        appendBubble("You", trimmed, "user-bubble");
        input.value = "";
        micStatus.textContent = "Processing...";

        fetch("/api/assistant", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ message: trimmed })
        })
            .then(function (res) {
                return res.json();
            })
            .then(function (data) {
                micStatus.textContent = "Ready";
                var replyText = data.reply || "Done.";
                appendBubble("AURA", replyText, "bot-bubble");
                speakText(replyText);

                if (data.timer_seconds && data.timer_seconds > 0) {
                    startStudyTimer(data.timer_seconds, data.timer_label);
                }

                if (data.open_url && data.open_url !== "") {
                    window.open(data.open_url, "_blank", "noopener");
                }

                if (data.redirect_url && data.redirect_url !== "") {
                    setTimeout(function () {
                        window.location.href = data.redirect_url;
                    }, 700);
                } else if (data.refresh_reminders) {
                    setTimeout(function () {
                        window.location.reload();
                    }, 900);
                }
            })
            .catch(function () {
                micStatus.textContent = "Error";
                appendBubble("AURA", "Could not reach the server. Please try again.", "bot-bubble");
            });
    }

    if (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            sendCommand(input.value);
        });
    }

    if (voiceToggleBtn) {
        voiceToggleBtn.addEventListener("click", function () {
            voiceEnabled = !voiceEnabled;
            if (voiceEnabled) {
                voiceToggleBtn.textContent = "Voice Reply: On";
                voiceToggleBtn.setAttribute("aria-pressed", "true");
            } else {
                voiceToggleBtn.textContent = "Voice Reply: Off";
                voiceToggleBtn.setAttribute("aria-pressed", "false");
                if ("speechSynthesis" in window) {
                    window.speechSynthesis.cancel();
                }
            }
        });
    }

    if (timerStopBtn) {
        timerStopBtn.addEventListener("click", function () {
            stopStudyTimer();
            appendBubble("AURA", "Study timer stopped.", "bot-bubble");
        });
    }

    for (var i = 0; i < quickButtons.length; i++) {
        quickButtons[i].addEventListener("click", function () {
            var cmd = this.getAttribute("data-cmd");
            if (cmd) {
                sendCommand(cmd);
            }
        });
    }

    // Browser Web Speech API for voice input
    var SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (micBtn) {
        if (!SpeechRecognition) {
            micBtn.disabled = true;
            micBtn.textContent = "No Mic API";
        } else {
            var recognition = new SpeechRecognition();
            recognition.lang = "en-US";
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;

            micBtn.addEventListener("click", function () {
                micStatus.textContent = "Listening...";
                micBtn.textContent = "Listening...";
                try {
                    recognition.start();
                } catch (err) {
                    micStatus.textContent = "Ready";
                    micBtn.textContent = "Mic";
                }
            });

            recognition.onresult = function (event) {
                var transcript = event.results[0][0].transcript;
                micBtn.textContent = "Mic";
                micStatus.textContent = "Ready";
                sendCommand(transcript);
            };

            recognition.onerror = function () {
                micBtn.textContent = "Mic";
                micStatus.textContent = "Mic error";
            };

            recognition.onend = function () {
                micBtn.textContent = "Mic";
                if (micStatus.textContent === "Listening...") {
                    micStatus.textContent = "Ready";
                }
            };
        }
    }
})();
