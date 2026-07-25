import zipfile
with zipfile.ZipFile('routes_v2.zip') as z:
    for name in z.namelist()[:100]:
        print(name)
