
function showBloomshowBloomAlert(message) {
    const oldPopup = document.getElementById("bloomshowBloomAlertOverlay");

    if (oldPopup) {
        oldPopup.remove();
    }

    const overlay = document.createElement("div");
    overlay.id = "bloomshowBloomAlertOverlay";

    overlay.style.cssText = `
        position: fixed;
        inset: 0;
        background: rgba(50, 20, 30, 0.45);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 99999;
        padding: 20px;
    `;

    const popup = document.createElement("div");

    popup.style.cssText = `
        background: #fffaf7;
        width: 100%;
        max-width: 380px;
        padding: 28px;
        border-radius: 20px;
        text-align: center;
        box-shadow: 0 8px 30px rgba(0,0,0,0.2);
        font-family: Georgia, serif;
        color: #684c4c;
    `;

    const heading = document.createElement("h2");
    heading.textContent = "Bloom and Glow says ♡";
    heading.style.color = "#b75d78";

    const messageText = document.createElement("p");
    messageText.textContent = message;
    messageText.style.lineHeight = "1.6";

    const button = document.createElement("button");
    button.textContent = "Okay";
    button.style.cssText = `
        background: #bd6c85;
        color: white;
        border: none;
        padding: 11px 28px;
        border-radius: 25px;
        cursor: pointer;
        margin-top: 15px;
        font-size: 15px;
    `;

    button.onclick = () => overlay.remove();

    popup.append(heading, messageText, button);
    overlay.appendChild(popup);
    document.body.appendChild(overlay);
}
