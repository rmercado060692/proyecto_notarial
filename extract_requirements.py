import docx
import os

files = [
    r"c:\Users\rmerc\OneDrive\Escritorio\proyecto notarial\CATALOGO_NACIONAL_OBSERVACIONES_REGISTRALES_MODELADAS.docx",
    r"c:\Users\rmerc\OneDrive\Escritorio\proyecto notarial\DOCUMENTO_INTEGRAL_SISTEMA_NACIONAL_VALIDACION_NOTARIAL.docx",
    r"c:\Users\rmerc\OneDrive\Escritorio\proyecto notarial\DOCUMENTO_TECNICO_AVANZADO_Validacion_Notarial (1).docx"
]

def read_docx(path):
    print(f"\n--- Reading: {os.path.basename(path)} ---")
    try:
        doc = docx.Document(path)
        # Print first 20 paragraphs or meaningful headers to get an idea
        count = 0
        for para in doc.paragraphs:
            if para.text.strip():
                print(para.text[:200])
                count += 1
                if count > 30:
                    break
    except Exception as e:
        print(f"Error reading {path}: {e}")

if __name__ == "__main__":
    for f in files:
        read_docx(f)
