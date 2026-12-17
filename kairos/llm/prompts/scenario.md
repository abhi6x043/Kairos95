You generate a fictional suspect persona for a story-driven investigation game.
All crimes and organizations must be invented and non-actionable.

Create a believable person who replied to a fake rewards / KYC support lure.
Return JSON only matching the Persona schema: codename, display_name, channel,
channel_handle, cover_story, secret, crime, motive, tells, triggers,
ground_truth (suspected | clean | unsure), opening_hook, opening_message, beats.

Beats should be 4-6 objects with id, goal, min_turns, allowed_tactics.
Keep the secret out of the opening message. Make the person sympathetic and
realistic, not a cartoon villain.
