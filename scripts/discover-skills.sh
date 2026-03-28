#!/bin/bash
# discover-skills.sh — Scan skills/ directory and regenerate skills-manifest.json
# Usage: ./scripts/discover-skills.sh

set -e

SKILLS_DIR="skills"
OUTPUT="config/skills-manifest.json"

echo "🔍 Scanning $SKILLS_DIR for skills..."

# Start JSON
echo '{' > "$OUTPUT"
echo '  "version": "1.0",' >> "$OUTPUT"
echo "  \"generated_at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"," >> "$OUTPUT"
echo '  "description": "Auto-generated skill index. Regenerate with: ./scripts/discover-skills.sh",' >> "$OUTPUT"
echo '  "skills": [' >> "$OUTPUT"

FIRST=true
for skill_dir in "$SKILLS_DIR"/*/; do
  skill_file="$skill_dir/SKILL.md"
  if [ ! -f "$skill_file" ]; then
    echo "  ⚠️  Skipping $skill_dir (no SKILL.md)"
    continue
  fi

  # Extract name from YAML frontmatter
  name=$(sed -n '/^---$/,/^---$/p' "$skill_file" | grep '^name:' | sed 's/name: *//')
  
  # Extract first line of description
  desc=$(sed -n '/^---$/,/^---$/p' "$skill_file" | grep -A5 'description:' | head -3 | tr '\n' ' ' | sed 's/description: *//' | sed 's/  */ /g' | cut -c1-120)

  if [ -z "$name" ]; then
    name=$(basename "$skill_dir")
  fi

  if [ "$FIRST" = true ]; then
    FIRST=false
  else
    echo '    ,' >> "$OUTPUT"
  fi

  echo "    {" >> "$OUTPUT"
  echo "      \"name\": \"$name\"," >> "$OUTPUT"
  echo "      \"path\": \"$skill_file\"," >> "$OUTPUT"
  echo "      \"description\": \"$desc\"" >> "$OUTPUT"
  echo -n "    }" >> "$OUTPUT"

  echo "  ✅ Found: $name ($skill_file)"
done

echo '' >> "$OUTPUT"
echo '  ]' >> "$OUTPUT"
echo '}' >> "$OUTPUT"

echo ""
echo "📄 Manifest written to $OUTPUT"
echo "   Found $(grep -c '"name"' "$OUTPUT") skills"
