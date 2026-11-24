import csv
import os

input_path = os.path.join(os.path.dirname(__file__), '..', 'datos', 'credit_risk_dataset.csv')
raw_backup_path = os.path.join(os.path.dirname(__file__), '..', 'datos', 'credit_risk_dataset_raw.csv')
output_path = os.path.join(os.path.dirname(__file__), '..', 'datos', 'credit_risk_dataset.csv')

# Backup original if not already backed up
if not os.path.exists(raw_backup_path):
    with open(input_path, 'r', encoding='utf-8') as src, open(raw_backup_path, 'w', encoding='utf-8') as dst:
        dst.write(src.read())
    print(f"Backup creado en: {raw_backup_path}")

# Read raw data
with open(raw_backup_path, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    rows = list(reader)

total_original = len(rows)

# 1. Deduplication
unique_rows = []
seen = set()
duplicates = 0
for r in rows:
    key = tuple(r[col] for col in fieldnames)
    if key in seen:
        duplicates += 1
    else:
        seen.add(key)
        unique_rows.append(r)

# 2. Filter illogical outliers
filtered_rows = []
for r in unique_rows:
    try:
        age = float(r['person_age'])
        if age > 100:
            continue
    except (ValueError, TypeError):
        pass
    
    emp_str = r['person_emp_length'].strip()
    if emp_str:
        try:
            emp = float(emp_str)
            if emp > 60:
                continue
        except (ValueError, TypeError):
            pass
            
    filtered_rows.append(r)

# 3. Calculate medians for imputation
emp_vals = []
rate_vals = []
for r in filtered_rows:
    emp_s = r['person_emp_length'].strip()
    if emp_s:
        emp_vals.append(float(emp_s))
    rate_s = r['loan_int_rate'].strip()
    if rate_s:
        rate_vals.append(float(rate_s))

emp_vals.sort()
rate_vals.sort()
median_emp = int(round(emp_vals[len(emp_vals) // 2]))
median_rate = round(rate_vals[len(rate_vals) // 2], 2)

# 4. Impute, format person_emp_length as integer, and add ID
clean_rows = []

for idx, r in enumerate(filtered_rows, start=1):
    new_row = {'id': idx}
    
    for col in fieldnames:
        val = r[col].strip()
        if col == 'person_emp_length':
            if not val:
                val = str(median_emp)
            else:
                # Format strictly as integer string (e.g. "5" instead of "5.0")
                # to prevent PostgreSQL syntax error 22P02 for bigint
                val = str(int(round(float(val))))
        elif col == 'loan_int_rate' and not val:
            val = str(median_rate)
        new_row[col] = val
        
    clean_rows.append(new_row)

# 5. Write clean CSV
new_fieldnames = ['id'] + fieldnames
with open(output_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=new_fieldnames)
    writer.writeheader()
    writer.writerows(clean_rows)

print(f"Archivo limpio guardado con éxito en: {output_path}")

# Also copy clean version to user Downloads folder for easy Supabase upload
downloads_path = os.path.expanduser(r'~\Downloads\credit_risk_dataset_clean.csv')
with open(downloads_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=new_fieldnames)
    writer.writeheader()
    writer.writerows(clean_rows)
print(f"Copia lista para Supabase guardada en: {downloads_path}")
