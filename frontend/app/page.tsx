import { ContactLinks } from "../components/site/contact-links";
import { BookSpread, ContentsSheet } from "../components/site/contents-sheet";
import { PlansSection } from "../components/site/plans-section";
import { SiteFooter, SiteHeader } from "../components/site/site-chrome";
import styles from "../components/site/site.module.css";

export const metadata = {
  title: "ConferenceBookManager: proceedings books for universities and conference organizers",
  description:
    "Turn accepted papers and posters into a typeset proceedings book with contents, front matter, page numbers and a print-ready PDF. Annual plans for universities and independent organizers.",
};

const STEPS = [
  ["Upload the papers", "Drop in the accepted PDFs or Word files. Titles, authors and abstracts are read from each paper for you to check."],
  ["Review and order", "Correct what the extraction missed, mark papers final and arrange them into sessions or chapters."],
  ["Add the front matter", "Preface, committees and messages, your cover and logos, with a formatting template for the whole volume."],
  ["Check and preview", "Preflight lists anything that would spoil the print. Page through the finished book before it exists."],
  ["Create the PDF", "One print-ready file with contents, running heads and page numbers, built in the background while you work."],
];

const FEATURES = [
  ["Paper import", "PDF and Word uploads, size and type checks, and a warning when the same file is uploaded twice."],
  ["Poster Books", "Import poster images with a CSV of titles and authors; every image is checked before it is accepted."],
  ["Formatting templates", "Margins, type and page numbering set once per book and applied to every page."],
  ["Preflight", "Missing metadata, unprocessed files and unsupported characters are flagged before printing."],
  ["Background generation", "Large books build in the background with progress you can follow, cancel or retry."],
  ["Staff roles", "Owners, editors and viewers: invite colleagues and decide who may edit, generate or delete."],
  ["Conference data sync", "Read conferences straight from your institution's database, read-only, with a preview before every sync."],
  ["History and audit log", "Every generated PDF and every important change is recorded with who did it and when."],
];

const FAQ = [
  [
    "Do we need to install anything?",
    "No. ConferenceBookManager runs in the browser. Your team signs in, uploads papers and downloads the finished PDF.",
  ],
  [
    "Which files can we upload?",
    "Papers as PDF or Word (.docx); posters as PNG or JPEG with a CSV listing titles, authors and file names. Original files are kept exactly as uploaded.",
  ],
  [
    "Which scripts print correctly?",
    "Latin, Greek and Cyrillic text prints with embedded fonts. Devanagari and Chinese or Japanese text cannot be typeset in the PDF yet; preflight warns you when a book contains them.",
  ],
  [
    "Can an independent conference organizer subscribe?",
    "Yes. Choose “Independent conference organizer” when you register. You get the same workspace, roles and book tools as a university.",
  ],
  [
    "How does payment work?",
    "You pay once a year through Razorpay by UPI, card or net banking. Card and bank details go to Razorpay, never to us. Your account is activated only after our server has confirmed the payment with Razorpay.",
  ],
  [
    "What happens after we pay?",
    "Your organization receives an organization ID and an email with a one-time link to set the owner's password. The link is valid for 72 hours, and you can ask for a new one from your registration page.",
  ],
  [
    "What if the payment fails or we close the window?",
    "Nothing is charged and your registration is kept. Open the link from your confirmation email and pay when you are ready.",
  ],
  [
    "What happens at the end of the year?",
    "Your subscription runs for the period shown on your plan. Your books and files stay in your account; contact us to renew.",
  ],
];

export default function LandingPage() {
  return (
    <div className={styles.site}>
      <a className={styles.skip} href="#main">
        Skip to content
      </a>
      <SiteHeader sections />
      <main id="main">
        <section aria-labelledby="hero-title" className={styles.hero}>
          <div className={`${styles.wrap} ${styles.heroGrid}`}>
            <div>
              <p className={styles.heroKicker}>
                <b>New</b> Annual plans for universities and organizers
              </p>
              <h1 className={styles.heroTitle} id="hero-title">
                Your conference, bound as a book.
              </h1>
              <p className={styles.heroLede}>
                ConferenceBookManager turns accepted papers and posters into a typeset proceedings volume, with contents, front matter, running
                heads and page numbers, ready for print. No typesetter, no copy-pasting into a word processor.
              </p>
              <div className={styles.heroActions}>
                <a className={`${styles.button} ${styles.buttonGold}`} href="#plans">
                  See annual plans
                </a>
                <a className={styles.buttonQuiet} href="#how-it-works">
                  How it works
                </a>
              </div>
              <p className={styles.heroNote}>For universities, departments and independent conference organizers.</p>
            </div>
            <ContentsSheet />
          </div>
          <div className={styles.wrap}>
            <dl className={styles.heroStats}>
              <div>
                <dt className="visually-hidden">Book types</dt>
                <dd style={{ margin: 0 }}>
                  <b>2 books</b>
                  <span>Research Paper Book and Poster Book per conference</span>
                </dd>
              </div>
              <div>
                <dt className="visually-hidden">Output</dt>
                <dd style={{ margin: 0 }}>
                  <b>A4 PDF</b>
                  <span>Print-ready, with contents and page numbers</span>
                </dd>
              </div>
              <div>
                <dt className="visually-hidden">Team</dt>
                <dd style={{ margin: 0 }}>
                  <b>3 roles</b>
                  <span>Owners, editors and viewers</span>
                </dd>
              </div>
              <div>
                <dt className="visually-hidden">Payment</dt>
                <dd style={{ margin: 0 }}>
                  <b>1 payment</b>
                  <span>A year, by UPI, card or net banking</span>
                </dd>
              </div>
            </dl>
          </div>
        </section>

        <section aria-labelledby="about-title" className={styles.section}>
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="about-title">
                One workspace from submissions to the printed volume
              </h2>
              <p className={styles.intro}>
                Proceedings are usually assembled by hand in the last week before a conference: files renamed, page numbers typed in, the contents
                rebuilt every time a paper moves. ConferenceBookManager does that assembly for you and keeps every paper exactly as its authors
                submitted it.
              </p>
            </div>
            <div className={styles.audiences}>
              <div className={styles.audience}>
                <h3 className={styles.h3}>Universities</h3>
                <p>
                  Run the proceedings for every conference your schools host from one institutional account. Each conference has its own Research
                  Paper Book and Poster Book, and your staff work in them with the permissions you give them.
                </p>
                <ul className={styles.ticks}>
                  <li>Conferences can be read from your own conference database</li>
                  <li>Owners, editors and viewers for different departments</li>
                  <li>Your data is kept apart from every other institution</li>
                </ul>
              </div>
              <div className={styles.audience}>
                <h3 className={styles.h3}>Independent conference organizers</h3>
                <p>
                  Societies, associations and organizing committees get the same tools without an institution behind them. Register, invite your
                  committee and publish the book under your conference's name.
                </p>
                <ul className={styles.ticks}>
                  <li>Annual plan, no long contracts</li>
                  <li>Your committee signs in with their own accounts</li>
                  <li>Print-ready PDF you can send to any printer or repository</li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        <section aria-labelledby="book-title" className={styles.section} id="book">
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="book-title">
                What goes into a Research Paper Book
              </h2>
              <p className={styles.intro}>
                Every part of the volume is assembled from the papers and settings you already have in the workspace, and rebuilt whenever you
                change them.
              </p>
            </div>
            <div className={styles.anatomy}>
              <BookSpread />
              <ol className={styles.parts}>
                <li>
                  <span className={styles.partKey}>1</span>
                  <b>Front matter</b>
                  <p>Preface, organizing and technical committees, messages and acknowledgements, numbered in roman.</p>
                </li>
                <li>
                  <span className={styles.partKey}>2</span>
                  <b>Contents</b>
                  <p>Built from your paper order, with titles, authors and the page each paper starts on.</p>
                </li>
                <li>
                  <span className={styles.partKey}>3</span>
                  <b>Running heads</b>
                  <p>The conference name stamped on every page, set once in the formatting template.</p>
                </li>
                <li>
                  <span className={styles.partKey}>4</span>
                  <b>The papers themselves</b>
                  <p>Each paper's original pages, fitted to A4 without retyping, so the authors' layout and equations survive.</p>
                </li>
                <li>
                  <span className={styles.partKey}>5</span>
                  <b>Page numbers</b>
                  <p>Continuous numbering across the whole volume, matching the contents exactly.</p>
                </li>
              </ol>
            </div>
            <p className={styles.posterNote}>
              Poster sessions get their own Poster Book: a catalogue of every poster with its title, authors and abstract, ordered by session and
              department, from the same workspace.
            </p>
          </div>
        </section>

        <section aria-labelledby="how-title" className={styles.section} id="how-it-works">
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="how-title">
                How it works
              </h2>
              <p className={styles.intro}>Five steps, in the order your committee already works.</p>
            </div>
            <ol className={styles.steps}>
              {STEPS.map(([title, text]) => (
                <li key={title}>
                  <b>{title}</b>
                  <p>{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section aria-labelledby="features-title" className={styles.section}>
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="features-title">
                Included in every plan
              </h2>
              <p className={styles.intro}>The tools are the same on every plan; plans differ in how many conferences and staff they cover.</p>
            </div>
            <dl className={styles.features}>
              {FEATURES.map(([term, description]) => (
                <div className={styles.feature} key={term}>
                  <dt>{term}</dt>
                  <dd>{description}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section aria-labelledby="why-title" className={styles.section}>
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="why-title">
                Why institutions choose it
              </h2>
            </div>
            <div className={styles.reasons}>
              <div className={styles.reason}>
                <h3>The authors' work stays untouched</h3>
                <p>Papers are placed into the book page by page, not retyped, so formulas, figures and references arrive exactly as submitted.</p>
              </div>
              <div className={styles.reason}>
                <h3>Nothing goes to print unchecked</h3>
                <p>Preflight and a full preview show every page and every problem before the PDF is made, while there is still time to fix it.</p>
              </div>
              <div className={styles.reason}>
                <h3>Your data belongs to your institution</h3>
                <p>Each organization's conferences, papers and staff are kept separate, and the conference database is only ever read, never changed.</p>
              </div>
              <div className={styles.reason}>
                <h3>The last week before the conference gets shorter</h3>
                <p>A late paper or a changed order means a new PDF in minutes, with the contents and page numbers already right.</p>
              </div>
            </div>
          </div>
        </section>

        <section aria-labelledby="plans-title" className={`${styles.section} ${styles.plansBand}`} id="plans">
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="plans-title">
                Annual plans
              </h2>
              <p className={styles.intro}>
                One payment a year covers your organization. Choose a plan, register your organization, pay securely, and set your password from the
                activation email.
              </p>
            </div>
            <PlansSection />
          </div>
        </section>

        <section aria-labelledby="faq-title" className={styles.section} id="faq">
          <div className={styles.wrap}>
            <div className={styles.sectionHead}>
              <h2 className={styles.h2} id="faq-title">
                Questions
              </h2>
            </div>
            <div className={styles.faq}>
              {FAQ.map(([question, answer]) => (
                <details key={question}>
                  <summary>{question}</summary>
                  <p>{answer}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section aria-labelledby="contact-title" className={styles.section}>
          <div className={`${styles.wrap} ${styles.contact}`}>
            <h2 className={styles.h2} id="contact-title">
              Questions before you subscribe?
            </h2>
            <ContactLinks />
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
