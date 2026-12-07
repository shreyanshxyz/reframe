import type { ResumeBlock, ResumeStructure } from "@/lib/resume-structure";

function EntryHeading({ block }: { block: ResumeBlock }) {
  return (
    <>
      <p className="resume-entry-heading">
        <strong>{block.text}</strong>
        {block.date && <span>{block.date}</span>}
      </p>
      {(block.subtitle || block.location) && (
        <p className="resume-entry-subheading">
          <span>{block.subtitle}</span>
          {block.location && <span>{block.location}</span>}
        </p>
      )}
    </>
  );
}

function TextBlock({ block, section }: { block: ResumeBlock; section: string }) {
  const separator = section === "Technical Skills" ? block.text.indexOf(":") : -1;
  if (separator > 0) {
    return (
      <p className="resume-document-text">
        <strong>{block.text.slice(0, separator + 1)}</strong>{" "}
        {block.text.slice(separator + 1).trim()}
      </p>
    );
  }
  return <p className="resume-document-text">{block.text}</p>;
}

function BlockView({ block, section }: { block: ResumeBlock; section: string }) {
  return (
    <>
      {block.entry ? (
        <EntryHeading block={block} />
      ) : (
        block.text && <TextBlock block={block} section={section} />
      )}
      {block.bullets.length > 0 && (
        <ul className="resume-document-bullets">
          {block.bullets.map((bullet, index) => (
            <li key={index}>{bullet}</li>
          ))}
        </ul>
      )}
    </>
  );
}

export function ResumeDocument({ structure }: { structure: ResumeStructure }) {
  return (
    <div className="resume-document">
      <header className="resume-document-header">
        <h4>{structure.name}</h4>
        {structure.contact.length > 0 && (
          <p className="resume-document-contact">
            {structure.contact.map((part, index) => (
              <span key={`${part}-${index}`}>{part}</span>
            ))}
          </p>
        )}
      </header>
      {structure.sections.map((section, index) => (
        <section className="resume-document-section" key={`${section.title}-${index}`}>
          {section.title && <h5>{section.title}</h5>}
          {section.blocks.map((block, blockIndex) => (
            <BlockView key={blockIndex} block={block} section={section.title} />
          ))}
        </section>
      ))}
    </div>
  );
}
