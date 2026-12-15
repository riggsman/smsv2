import { useState } from "react";
import { api } from "@/lib/api/client";
import { downloadsDisabledMessage, isDownloadBlocked, useDownloadsAllowed } from "@/lib/downloads";
import { tx } from "@/lib/i18n/translate";
import { Card, CardHead, Table } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";

function slug(text) {
    return (text || "student").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "student";
}

/**
 * The student's own admission letter and transcript, for the student or a
 * parent on a verified link. Files are generated when requested and are not
 * stored. Buttons follow the school's download policy.
 */
export function FamilyDocuments({ student }) {
    const allowed = useDownloadsAllowed();
    const [busy, setBusy] = useState(null);
    const [notice, setNotice] = useState(null);
    if (!student || student.limited)
        return null;

    const name = slug(student.name);
    const documents = [
        {
            key: "letter",
            label: tx("common.admission-letter"),
            path: `/documents/admission-letters/${student.id}`,
            filename: `admission-letter-${name}.pdf`,
        },
        {
            key: "transcript",
            label: tx("common.transcript"),
            path: `/documents/transcripts/${student.id}`,
            filename: `transcript-${name}.pdf`,
        },
    ];

    const fetchFile = async (doc, download) => {
        if (!allowed) {
            setNotice(downloadsDisabledMessage());
            return;
        }
        setBusy(`${doc.key}:${download ? "d" : "v"}`);
        setNotice(null);
        try {
            if (download)
                await api.download(doc.path, doc.filename);
            else
                await api.open(`${doc.path}?inline=true`);
        }
        catch (caught) {
            setNotice(isDownloadBlocked(caught) ? downloadsDisabledMessage() : caught?.message || tx("common.the-document-could-not-be-generated"));
        }
        finally {
            setBusy(null);
        }
    };

    const action = (doc, download) => {
        const key = `${doc.key}:${download ? "d" : "v"}`;
        return (
            <button
                type="button"
                className={styles.btnGhost}
                disabled={!allowed || busy !== null}
                title={allowed ? undefined : downloadsDisabledMessage()}
                onClick={() => fetchFile(doc, download)}
            >
                {busy === key ? tx("common.generating") : download ? tx("common.download") : tx("common.view")}
            </button>
        );
    };

    return (
        <Card>
            <CardHead title={tx("common.my-documents")} />
            {!allowed || notice ? (
                <p className={`${styles.note} ${styles.negative}`}>{notice || downloadsDisabledMessage()}</p>
            ) : null}
            <Table head={[tx("common.document"), ""]}>
                {documents.map((doc) => (
                    <tr key={doc.key}>
                        <td>{doc.label}</td>
                        <td><span className={styles.actions}>{action(doc, false)}{action(doc, true)}</span></td>
                    </tr>
                ))}
            </Table>
        </Card>
    );
}
