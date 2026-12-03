# Lost-Found-Portal
A Flask web application for reporting, matching, and recovering lost and found items with image upload &amp; live camera capture, keyword-based private matching, real-time match notifications, post-match chat, user profiles, and an Admin Desk for user &amp; dispute management.




Key Features

Photo Upload & Live Camera Capture: Attach item photos via drag-and-drop upload or take a real-time snapshot using the browser camera (getUserMedia), complete with click-to-zoom lightbox previews.

Keyword-Only Private Matching: Found items remain private and are only visible to lost-ticket holders when both category and keywords match (scored further by location overlap and date proximity).

Direct Description Detail Tags: One-click helper tags (Colour, Brand/Model, Contents, Material, Condition, Marks/Stickers) to improve keyword match accuracy.

Live Match Notifications: Header notification bell and toast alerts notify users when matching found items appear or when a match is confirmed.

Post-Match Live Chat: Built-in one-to-one messaging between the owner and finder activates strictly after a match is confirmed.

User Profile Management: Users can view personal recovery stats and update their contact details or password at /profile.

Admin Desk: Administrators can create, edit, suspend/activate, or delete users, resolve complaints/inquiries, and verify item handovers.

MySQL + Automatic SQLite Fallback: Connects to MySQL when configured via .env, or automatically runs on a local SQLite database (lost_found_portal.db) out of the box
