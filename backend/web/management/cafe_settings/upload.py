from app.core.uploads import KIND_PHOTO, UploadRule

RULE = UploadRule(
    kinds=frozenset({KIND_PHOTO}),
    unreadable_note="Unggah gambar logo.",
    not_saved="Logo struk gagal disimpan. Coba lagi.",
)
