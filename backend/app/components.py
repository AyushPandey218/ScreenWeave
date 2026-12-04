"""Export named, typed React primitives shared by all reconstructed instances."""


def componentize(layout,files,tailwind):
    declarations='''import type {MouseEventHandler} from 'react';
export type ReconstructedElementData = {id:string;type:string;text?:string;src?:string;placeholder?:string};
export type ElementProps = {element:ReconstructedElementData;className?:string};
export function ReconstructedButton({element,className,onClick}:ElementProps & {onClick?:MouseEventHandler<HTMLButtonElement>}) {return <button id={element.id} className={className} type="button" onClick={onClick}>{element.text??''}</button>;}
export function ReconstructedInput({element,className}:ElementProps) {return <input id={element.id} className={className} placeholder={element.placeholder} aria-label={element.placeholder||element.text||'Input'} autoComplete="off"/>;}
export function ReconstructedText({element,className}:ElementProps) {return <div id={element.id} className={className}>{element.text??''}</div>;}
export function ReconstructedImage({element,className}:ElementProps) {return <img id={element.id} className={className} src={element.src} alt={element.text||'Reconstructed graphic'}/>;}
export function ReconstructedCard({element,className}:ElementProps) {return <div id={element.id} className={className} aria-hidden="true"/>;}
export function ReconstructedElement(props:ElementProps) {switch(props.element.type){case 'button':return <ReconstructedButton {...props}/>;case 'input':return <ReconstructedInput {...props}/>;case 'text':return <ReconstructedText {...props}/>;case 'image':return <ReconstructedImage {...props}/>;default:return <ReconstructedCard {...props}/>;}}
'''
    files['src/components.tsx']=declarations
    imports='import layout from "./layout.json";\nimport {ReconstructedElement} from "./components";\n'
    if tailwind:
        imports+='import {elementClasses,pageClasses} from "./classes";\n'
    render='<ReconstructedElement key={element.id} element={element}'+(' className={elementClasses[element.id]}' if tailwind else '')+'/>'
    page='"page "+pageClasses' if tailwind else '"page"'
    body='{layout.elements.map(element=>'+render+')}'
    files['src/App.tsx']=imports+'export default function App(){return <main className={'+page+'}>'+body+'</main>;}\n'
    files['README.md']+='\n## Reusable components\nNamed typed Button, Input, Text, Image and Card primitives live in src/components.tsx. ReconstructedButton accepts onClick. These are reusable primitives, not inferred business logic or automatically discovered composite card templates.\n\n'+'The layout preserves the source viewport.\n'
