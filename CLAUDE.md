# GURKAN AI - CLAUDE.md

Her işe başlamadan KURALLAR.md'yi oku ve uy

## File Operations Rules

### Deletion Prohibited
- **Never** use `del`, `rm`, `rmdir`, or `Remove-Item` to delete any file
- Instead of deleting, move unnecessary files to `_cop` folder
- This applies to all files in the project

### Protected Directories/Folders
- **Never modify** these folders:
  - `GURKAN_AI_Bilgi_Bankasi_Karantina`
  - `indeks_yedek`
  - `indeks_yedek_2`
  - `GURKAN_AI_TEMIZLIK_RAPORU_*` (any folder matching this pattern)

### Bulk Note Modification
- When modifying notes in `GURKAN_AI_Bilgi_Bankasi`:
  - Be careful not to delete or lose original source URLs
  - Preserve the frontmatter metadata (`baslik`, `kaynak`, `tarih`, etc.)
  - Only update content fields as needed, not the structural elements
  - Keep backup copies before bulk changes

### Index Folder Protocol
- **Before writing to** `indeks` folder:
  1. First copy the current contents to `indeks_yedek_3`
  2. Then proceed with the write operation
  3. This ensures a recovery point exists before any modifications

### General Guidelines
- Always check if a file/folder name matches the protected patterns before operating
- When in doubt, create a backup before making changes
- The `_cop` folder is the designated place for files that would otherwise be deleted
- Respect the integrity of the knowledge bank and index structures